"""Synthetic controls. Only capture() runs a checker, always the literal below."""
import json
from pathlib import Path
from subprocess import SubprocessError
from tempfile import TemporaryDirectory

from .intake import regular
from .protocol import BUILD, ROOT, digest, encode, tool

SOURCE = ROOT / "evidence/handoff/delivery-01"
OUTPUT = ROOT / "evidence/controls.json"
WRONG = b"print('[]')\n"
CASES = [
    ("unchanged", "Keep both originals and the receipt.", "task pin and receipt", 3,
     "example.json matches the task pin. checker.py still requires content review."),
    ("missing", "Remove checker.py.", "inventory", 1,
     "required original artifact is missing"),
    ("changed", "Change line 3 to 5 in example.json. Also test an updated receipt.",
     "receipt digest and task pin", 1, "original file size or digest differs from the receipt"),
    ("wrong-run", "Replace only the receipt run ID with delivery-02.", "attempt binding", 1,
     "unexpected attempt identifier"),
    ("blocked", "Report a stop with no artifacts and all checks not-run.", "outcome", 2,
     "Report the blocker without claiming completion."),
    ("wrong-code", "Replace checker.py and update its receipt. Pass claims are simulated.",
     "independent behavior", 3, "Require content review. The checker misses both findings."),
]


def _raw(result):
    return {"exit": result.returncode, "stdout": result.stdout.decode(),
            "stderr": result.stderr.decode()}


def _verify(folder, pin, run, code, expectation):
    originals = [] if code == 2 else [folder / "originals"]
    result = _raw(tool("verify", folder / "task.json", folder / "receipt.json", *originals,
                       "--pin", pin, "--run", run))
    if result["exit"] != code:
        raise ValueError(f"unexpected verifier result {result}")
    if code == 1:
        if result["stdout"] or result["stderr"] != f"Invalid evidence: {expectation}\n":
            raise ValueError(f"unexpected rejection {result}")
    else:
        report = json.loads(result["stdout"])
        if result["stderr"] or report["acceptance"] != "requires-human-decision":
            raise ValueError("unexpected acceptance")
        if code == 3 and (report["status"] != "needs-content-review"
                          or report["matched_task_pins"] != ["example.json"]
                          or report["receipt_only"] != ["checker.py"]):
            raise ValueError("unexpected pin coverage")
        if code == 2 and (report["status"] != "blocked" or not report["reported_blocker"]):
            raise ValueError("missing blocker")
    return result


def _behavior(folder, live):
    fixture = regular(ROOT / "examples/broken/index.md")
    context = json.loads(regular(folder / "task.json"))["context"]
    if f"examples/broken/index.md {digest(fixture)}" not in context:
        raise ValueError("unexpected broken fixture")
    script = folder / "originals/checker.py"
    if regular(script) != WRONG:
        raise ValueError("unexpected control program")
    expected = {"exit": 1, "stdout": regular(folder / "originals/example.json").decode(), "stderr": ""}
    if live:
        from .restrict import run

        site = folder / "broken"
        site.mkdir()
        (site / "index.md").write_bytes(fixture)
        actual = _raw(run(script, site, ["--json"]))
    else:
        actual = json.loads(regular(OUTPUT))["controls"][-1]["behavior"]["observed"]
    # The literal prints one empty list and exits normally. Compare canonical
    # bytes so the archived return code must be integer 0, not false or 0.0.
    prediction = {"exit": 0, "stdout": "[]\n", "stderr": ""}
    if encode(actual) != encode(prediction) or actual["stdout"] == expected["stdout"]:
        raise ValueError(f"wrong-code intervention did not reproduce {actual}")
    return {"source": WRONG.decode(), "args": ["broken", "--json"],
            "index_sha256": digest(fixture), "runner": "lab.restrict.run",
            "expected": expected, "observed": actual, "pass": False}


def _controls(live):
    pin = json.loads(regular(SOURCE / "pin.json"))["task_sha256"]
    run = regular(SOURCE / "expected-run.txt").decode().strip()
    records = []
    for name, intervention, layer, code, outcome in CASES:
        with TemporaryDirectory() as temp:
            folder = Path(temp).resolve()
            (folder / "originals").mkdir()
            for file in ("task.json", "receipt.json", "originals/checker.py", "originals/example.json"):
                (folder / file).write_bytes(regular(SOURCE / file))
            receipt = folder / "receipt.json"
            data = json.loads(regular(receipt))
            checker = folder / "originals/checker.py"
            example = folder / "originals/example.json"
            record = {"id": name, "kind": "synthetic", "intervention": intervention,
                      "layer": layer, "expected": {"exit": code, "outcome": outcome}}
            if name == "missing":
                checker.unlink()
            elif name == "changed":
                old = regular(example)
                new = old.replace(b'"line":3', b'"line":5', 1)
                if new == old or len(new) != len(old):
                    raise ValueError("expected equal-size substitution")
                example.write_bytes(new)
            elif name == "wrong-run":
                data["run_id"] = "delivery-02"
                receipt.write_bytes(encode(data))
            elif name == "blocked":
                checker.unlink()
                example.unlink()
                data.update(outcome="blocked", artifacts={}, blocker="Synthetic stop before testing",
                            checks=dict.fromkeys(data["checks"], "not-run"))
                receipt.write_bytes(encode(data))
            elif name == "wrong-code":
                checker.write_bytes(WRONG)
                data["artifacts"]["checker.py"] = {"sha256": digest(WRONG), "bytes": len(WRONG)}
                receipt.write_bytes(encode(data))
            if name in {"wrong-run", "blocked", "wrong-code"}:
                record["synthetic_receipt"] = data
            record["verifier"] = _verify(folder, pin, run, code, outcome)
            if name == "changed":
                data["artifacts"]["example.json"]["sha256"] = digest(new)
                receipt.write_bytes(encode(data))
                reason = "reported digest differs from pinned artifact digest"
                record["updated_receipt"] = {"synthetic_receipt": data,
                                             "expected": {"exit": 1, "outcome": reason},
                                             "verifier": _verify(folder, pin, run, 1, reason)}
            if name == "wrong-code":
                record["behavior"] = _behavior(folder, live)
            records.append(record)
    return {"source": str(SOURCE.relative_to(ROOT)), "task_sha256": pin, "expected_run": run,
            "verifier_sha256": BUILD, "controls": records}


def capture():
    """One-time live collection into a new file."""
    try:
        if OUTPUT.exists() or OUTPUT.is_symlink():
            raise ValueError("controls already captured")
        data = _controls(live=True)
        with OUTPUT.open("xb") as target:
            target.write(encode(data))
    except (OSError, RuntimeError, LookupError, TypeError, SubprocessError) as error:
        raise ValueError("control capture failed") from error


def replay():
    """Rerun trusted verification and check the archived behavioral observation."""
    try:
        data = _controls(live=False)
        if regular(OUTPUT) != encode(data):
            raise ValueError("synthetic control record mismatch")
        return data["controls"]
    except (OSError, RuntimeError, LookupError, TypeError, SubprocessError) as error:
        raise ValueError("control replay failed") from error


if __name__ == "__main__":
    print(f"{len(replay())} synthetic controls reproduced, checker execution skipped")
