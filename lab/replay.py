"""Recheck the historical run from data, without executing archived code."""
import json
from pathlib import Path

from . import controls
from .intake import LIVE, regular, verification
from .protocol import PROTOCOL, ROOT, assignment, contract, digest, encode, plan, read, tool
from .report import render
from .scoring import score


class MissingLive(ValueError):
    """Live evidence has its own exit status."""


def inventory(root):
    result = {}

    def collect(folder):
        if folder.is_symlink():
            raise ValueError(f"linked directory {folder}")
        for path in sorted(folder.iterdir()):
            if path.is_symlink():
                raise ValueError(f"link in evidence {path.name}")
            if path.is_dir():
                collect(path)
            else:
                result[path.relative_to(root).as_posix()] = digest(regular(path))

    for name in ("evidence", "protocol", "examples", "vendor"):
        if not (root / name).exists():
            if name == "evidence":
                raise MissingLive("missing evidence directory")
            raise ValueError(f"missing {name}")
        collect(root / name)
    return result


def check_lock(root=ROOT):
    expected = json.loads(regular(root / "evidence.lock.json"))
    actual = inventory(root)
    missing = expected.keys() - actual.keys()
    live = [p for p in missing if p == "evidence/session.json"
            or p.startswith(("evidence/live/", "evidence/handoff/"))]
    if live:
        raise MissingLive(", ".join(sorted(live)))
    if expected != actual:
        changed = sorted(p for p in expected.keys() | actual.keys() if expected.get(p) != actual.get(p))
        raise ValueError("evidence inventory or digest mismatch: " + ", ".join(changed))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def handoff():
    folder = ROOT / "evidence/handoff/delivery-01"
    pin = read(folder / "pin.json")["task_sha256"]
    run = (folder / "expected-run.txt").read_text().strip()
    result = tool("verify", folder / "task.json", folder / "receipt.json", folder / "originals",
                  "--pin", pin, "--run", run)
    require(result.returncode == 3 and not result.stderr
            and result.stdout == regular(folder / "verifier.json"), "handoff verifier mismatch")
    verdict = json.loads(result.stdout)
    require(verdict["matched_task_pins"] == ["example.json"]
            and verdict["receipt_only"] == ["checker.py"], "unexpected handoff coverage")
    review = read(folder / "review.json")
    require(review["run_id"] == run and review["task_sha256"] == pin
            and review["decision"] == "pass" and not review["material_findings"]
            and len(review["independent_tests"]) == 6
            and all(t["outcome"] == "pass" for t in review["independent_tests"]),
            "independent review mismatch")
    for name, sha in review["inputs"].items():
        if Path(name).is_absolute() or ".." in Path(name).parts:
            raise ValueError("unsafe review path")
        require(digest(regular(ROOT / name)) == sha, f"review input changed: {name}")


def replay_one(run, live=LIVE):
    entry = plan()[run]
    folder = live / run
    meta = read(folder / "intake.json")
    require(meta["kind"] == "live" and all(meta[k] == v for k, v in entry.items()),
            f"run metadata mismatch {run}")
    inputs = {"starter.py": digest(regular(PROTOCOL / "starter.py")),
              "assignment.txt": digest(assignment(entry["task"]))}
    names = ["started.txt", "finished.txt", "originals/checker.py"]
    if entry["arm"] == "aet":
        names.append("receipt.json")
        spec = PROTOCOL / "tasks" / entry["task"]
        frozen = regular(spec / "task.json")
        inputs["task.json"] = digest(frozen)
        require(frozen == contract(entry["task"])
                and read(spec / "pin.json")["task_sha256"] == digest(frozen), "changed task")
    files = {p: digest(regular(folder / p)) for p in names}
    require(inputs == meta["input_sha256"] and files == meta["return_sha256"],
            f"input or return mismatch {run}")
    checked = verification(entry, folder)
    require(checked == read(folder / "verifier.json"), f"verification differs {run}")
    review = read(folder / "review.json")
    require(review["sha256"] == files["originals/checker.py"]
            and review["safe_to_test"] is True, f"missing inspection {run}")
    row = score(run, live)
    require(regular(folder / "score.json") == encode(row), f"rescoring mismatch {run}")
    return row


def replay(compare=True):
    check_lock()
    session = read(ROOT / "evidence/session.json")
    runs = plan()
    require(list(runs) == session["dispatch_order"] and len(runs) == 6
            and set(runs) == {p.name for p in LIVE.iterdir()}, "pilot roster mismatch")
    handoff()
    rows = [replay_one(name) for name in runs]
    require(len(controls.replay()) == 6, "control roster mismatch")
    if compare:
        require(regular(ROOT / "RESULTS.md") == render(rows).encode(), "stale report")
    return rows
