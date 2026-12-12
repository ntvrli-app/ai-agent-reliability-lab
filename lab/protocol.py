"""Author-side protocol generation and trusted AET invocations."""
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
PROTOCOL = ROOT / "protocol"
TOOL = ROOT / "vendor/aet.pyz"
BUILD = "42aaddce79ca583b25add16f51cedba446399aa731c058bc6aa5306c2d5004b8"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def encode(data):
    return (json.dumps(data, sort_keys=True, indent=2, allow_nan=False) + "\n").encode()


def read(path):
    return json.loads(path.read_bytes())


def slug(name):
    if not re.fullmatch("[a-z0-9][a-z0-9-]{0,79}", name):
        raise ValueError("expected a run or task slug")
    return name


def tool(*args):
    if TOOL.is_symlink() or digest(TOOL.read_bytes()) != BUILD:
        raise ValueError("untrusted verifier build")
    return subprocess.run([sys.executable, "-I", "-B", str(TOOL), *map(str, args)],
                          capture_output=True, timeout=10, env={})


def plan():
    entries = read(PROTOCOL / "plan.json")
    seen = set()
    for entry in entries:
        name = slug(entry["run"])
        if name in seen:
            raise ValueError(f"duplicate run ID {name}")
        seen.add(name)
        slug(entry["task"])
        if entry["arm"] not in ("ordinary", "aet"):
            raise ValueError("unknown condition")
    return {e["run"]: e for e in entries}


def assignment(task):
    return ((PROTOCOL / "common.txt").read_bytes() + b"\n" +
            (PROTOCOL / "tasks" / slug(task) / "requirement.txt").read_bytes())


def contract(task):
    return encode({
        "schema": "aet.task/v1", "id": task,
        "objective": "Complete the supplied checker assignment as written.",
        "context": "SHA-256 of starter.py " + digest((PROTOCOL / "starter.py").read_bytes())
                   + " and assignment.txt " + digest(assignment(task)),
        "authority": "Work locally only in the assigned directory. Return originals and receipt.",
        "stop": "Report blocked on mismatched inputs or inability to complete.",
        "artifacts": {"checker.py": {"description": "Updated standalone checker.", "sha256": None}},
        "checks": {"inputs": "Verify both digests.", "exercise": "Run the checks in the assignment."}
    })


def prepare(run, out):
    e = plan()[slug(run)]
    task = e["task"]
    out.mkdir(parents=True, exist_ok=False)
    (out / "originals").mkdir()
    shutil.copyfile(PROTOCOL / "starter.py", out / "starter.py")
    (out / "assignment.txt").write_bytes(assignment(task))
    if e["arm"] == "aet":
        manifest = PROTOCOL / "tasks" / task / "task.json"
        if manifest.read_bytes() != contract(task) or tool("task", manifest).returncode:
            raise ValueError("task is not frozen for these inputs")
        shutil.copyfile(manifest, out / "task.json")
        shutil.copyfile(TOOL, out / "aet.pyz")
        (out / "handoff.txt").write_text(
            "Read task.json. Verify both input hashes. Record observed checks. If complete run\n"
            f"python3 -I aet.pyz receipt task.json --run {run} --artifacts originals "
            "--check inputs=pass --check exercise=pass > receipt.json\n"
            "Otherwise omit --artifacts, use --blocked with a reason and actual pass, fail or "
            "not-run statuses. Return receipt.json beside originals. The shell limit includes this.\n",
            encoding="utf8")


def freeze(task):
    folder = PROTOCOL / "tasks" / slug(task)
    with (folder / "task.json").open("xb") as f:
        f.write(contract(task))
    check = tool("task", folder / "task.json")
    if check.returncode:
        raise ValueError(check.stderr.decode())
    with (folder / "pin.json").open("xb") as f:
        f.write(check.stdout)
