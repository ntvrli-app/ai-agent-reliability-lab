"""Capture first submissions as data. Trust only frozen inputs and the local build."""
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory

from .protocol import PROTOCOL, ROOT, assignment, digest, encode, plan, read, slug, tool

LIVE = ROOT / "evidence/live"


def regular(path, limit=2**20):
    """Small, single-link files only, in a quiescent physical directory."""
    path = Path(path).absolute()
    if any(p.is_symlink() for p in (path, *path.parents)):
        raise ValueError(f"link in input path {path.name}")
    info = path.stat()
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limit:
        raise ValueError(f"unsafe input {path.name}")
    return path.read_bytes()


def verification(entry, folder):
    if entry["arm"] == "ordinary":
        return {"status": "not-requested"}
    spec = PROTOCOL / "tasks" / entry["task"]
    pin = read(spec / "pin.json")["task_sha256"]
    result = tool("verify", spec / "task.json", folder / "receipt.json",
                  folder / "originals", "--run", entry["run"], "--pin", pin)
    return {"exit": result.returncode, "stdout": result.stdout.decode(),
            "stderr": result.stderr.decode()}


def import_attempt(run, source, calls, live=LIVE):
    """Snapshot one complete return without executing or importing its code."""
    entry = plan()[slug(run)]
    dest = live / run
    if dest.exists() or dest.is_symlink():
        raise ValueError(f"duplicate run ID {run}")
    if source.is_symlink() or (source / "originals").is_symlink():
        raise ValueError("linked input directory")
    if {p.name for p in (source / "originals").iterdir()} != {"checker.py"}:
        raise ValueError("missing or unexpected original")
    names = ["originals/checker.py", "started.txt", "finished.txt"]
    if entry["arm"] == "aet":
        names.append("receipt.json")
    expected = {"assignment.txt": assignment(entry["task"]),
                "starter.py": (PROTOCOL / "starter.py").read_bytes()}
    if entry["arm"] == "aet":
        expected["task.json"] = (PROTOCOL / "tasks" / entry["task"] / "task.json").read_bytes()
    if any(regular(source / p) != v for p, v in expected.items()):
        raise ValueError("changed assignment input")
    files = {name: regular(source / name) for name in names}
    record = {**entry, "kind": "live", "shell_calls_reported": calls,
              "input_sha256": {k: digest(v) for k, v in expected.items()},
              "return_sha256": {k: digest(v) for k, v in files.items()},
              "queue_seconds": None, "active_seconds": None, "missing_files": []}
    live.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=live) as temp:
        folder = Path(temp) / run
        (folder / "originals").mkdir(parents=True)
        for name, data in files.items():
            (folder / name).write_bytes(data)
        (folder / "intake.json").write_bytes(encode(record))
        (folder / "verifier.json").write_bytes(encode(verification(entry, folder)))
        os.rename(folder, dest)
    return record
