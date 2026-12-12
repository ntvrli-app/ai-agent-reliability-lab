"""Functional scoring consumes data only. The separate observe step is live-only."""
import base64
from collections import Counter
from datetime import datetime
import json
from pathlib import Path
from subprocess import TimeoutExpired
from tempfile import TemporaryDirectory
import time

from .intake import LIVE, regular
from .protocol import PROTOCOL, digest, encode, plan, read, slug

FIELDS = ("source", "line", "target", "reason")
LOCATIONS = ("first", "first", "relocated copy")


def cases(entry):
    values = read(PROTOCOL / "tasks" / slug(entry["task"]) / "cases.json")
    if not values or len({case["name"] for case in values}) != len(values):
        raise ValueError("missing tests or duplicate case")
    return values


def expected(case):
    rows = case["expected"]
    if "--json" in case.get("args", []):
        items = [dict(zip(FIELDS, row, strict=True)) for row in rows]
        return (json.dumps(items, sort_keys=True, separators=(",", ":")) + "\n").encode()
    return "".join("\t".join(map(str, row)) + "\n" for row in rows).encode()


def diagnostics(raw, case):
    text = raw.decode()
    if "--json" in case.get("args", []):
        rows = json.loads(text)
        if type(rows) is not list or any(set(row) != set(FIELDS) for row in rows):
            raise ValueError("invalid JSON rows")
        return Counter(tuple(r[key] for key in FIELDS) for r in rows)
    rows = Counter()
    for line in text.splitlines():
        source, n, target, reason = line.split("\t")
        rows[source, int(n), target, reason] += 1
    return rows


def evaluate(case, observations):
    if [x["root"] for x in observations] != list(LOCATIONS):
        raise ValueError("wrong execution count or root order")
    want = expected(case)
    code = int(bool(case["expected"]))
    outputs = [base64.b64decode(x["stdout_b64"], validate=True) for x in observations]
    successes = [raw == want and x["exit"] == code and not x["stderr_b64"]
                 for x, raw in zip(observations, outputs)]
    truth = Counter(map(tuple, case["expected"]))
    try:
        got = diagnostics(outputs[0], case)
        malformed = False
    except (ValueError, TypeError, KeyError, RecursionError):
        got = Counter()
        malformed = True
    return {"name": case["name"], "pass": all(successes), "exact": successes,
            "stable": len(set(outputs)) == 1, "malformed": malformed,
            "detected": sum((truth & got).values()), "missed": sum((truth - got).values()),
            "false_alarms": sum((got - truth).values())}


def score(run, live=LIVE):
    entry = plan()[slug(run)]
    folder = live / run
    raw = read(folder / "observations.json")
    if raw["sha256"] != digest(regular(folder / "originals/checker.py")):
        raise ValueError("observation bound to different bytes")
    tests = cases(entry)
    if set(raw["cases"]) != {c["name"] for c in tests}:
        raise ValueError("case inventory changed")
    measured = [evaluate(c, raw["cases"][c["name"]]) for c in tests]
    start, end = [datetime.fromisoformat((folder / name).read_text().strip())
                  for name in ("started.txt", "finished.txt")]
    if end < start or start.tzinfo is None or end.tzinfo is None:
        raise ValueError("invalid clock interval")
    meta = read(folder / "intake.json")
    verdict = read(folder / "verifier.json")
    evidence = {"original_received": True, "missing_files": meta["missing_files"],
                "receipt_verified": None, "reported_checks": None}
    if entry["arm"] == "aet":
        valid = verdict["exit"] in (0, 3)
        evidence.update(receipt_verified=valid,
                        reported_checks=json.loads(verdict["stdout"])["reported_checks"] if valid else {})
    return {**entry, "passed": sum(c["pass"] for c in measured), "cases": measured,
            "functional_pass": all(c["pass"] for c in measured), "evidence": evidence,
            "observed_seconds": int((end - start).total_seconds()),
            "shell_calls": meta["shell_calls_reported"],
            "review_ms": sum(x["ms"] for group in raw["cases"].values() for x in group),
            "invocations": sum(len(group) for group in raw["cases"].values()),
            **{k: sum(c[k] for c in measured) for k in ("detected", "missed", "false_alarms")}}


def observe(run, inspected_digest, live=LIVE):
    """Only for explicit collection, after an independent inspection by digest."""
    from .restrict import run as restricted

    entry = plan()[slug(run)]
    folder = live / run
    dest = folder / "observations.json"
    if dest.exists():
        raise ValueError("observations already exist")
    code = regular(folder / "originals/checker.py")
    review = read(folder / "review.json")
    if (digest(code) != inspected_digest or review["sha256"] != inspected_digest
            or review["safe_to_test"] is not True):
        raise ValueError("unreviewed return")
    groups = {}
    for case in cases(entry):
        group = groups[case["name"]] = []
        with TemporaryDirectory() as tmp:
            script = Path(tmp) / "checker.py"
            script.write_bytes(code)
            for location in dict.fromkeys(LOCATIONS):
                site = Path(tmp) / location
                site.mkdir()
                for name, value in case["files"].items():
                    if Path(name).is_absolute() or ".." in Path(name).parts:
                        raise ValueError("unsafe fixture")
                    path = site / name
                    path.parent.mkdir(parents=True, exist_ok=True)
                    path.write_bytes(value.encode())
            for location in LOCATIONS:
                begin = time.monotonic_ns()
                try:
                    result = restricted(script, Path(tmp) / location, case.get("args", []))
                    status, out, err = result.returncode, result.stdout, result.stderr
                    if err.startswith((b"bwrap:", b"prlimit:")):
                        raise RuntimeError("isolation setup failed")
                except TimeoutExpired:
                    status, out, err = None, b"", b"timeout"
                ms = (time.monotonic_ns() - begin) // 1_000_000
                group.append({"root": location, "exit": status, "ms": ms,
                              "stdout_b64": base64.b64encode(out).decode(),
                              "stderr_b64": base64.b64encode(err).decode()})
    with dest.open("xb") as f:
        f.write(encode({"sha256": digest(code), "cases": groups}))
    return score(run, live)
