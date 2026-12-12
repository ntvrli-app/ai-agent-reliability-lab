"""One offline command for a trusted checkout of the historical pilot."""
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from lab.replay import MissingLive, replay, require


def main():
    if sys.version_info < (3, 11):
        raise ValueError("require Python 3.11+")
    rows = replay()
    invocations = sum(row["invocations"] for row in rows)
    print(f"Verified {len(rows)} live records ({invocations} historical executions), "
          "product handoff, six synthetic controls and RESULTS.md.", flush=True)
    suite = unittest.TestSuite()
    for name in ("test_lab.py", "test_checker.py"):
        suite.addTests(unittest.defaultTestLoader.discover(str(ROOT / "tests"), pattern=name))
    require(suite.countTestCases() >= 23, "missing tests")
    require(unittest.TextTestRunner().run(suite).wasSuccessful(), "suite failed")
    scan = subprocess.run([sys.executable, "-I", "-B", "checker.py", ".", "--json",
                           "--exclude", "examples/broken"], cwd=ROOT, capture_output=True, timeout=30)
    require(scan.returncode == 0 and not scan.stderr and scan.stdout == b"[]\n",
            f"self-check failed: {scan.stdout!r} {scan.stderr!r}")
    print("PASS  Product tests, replay and repository documentation. No archived code executed.")


if __name__ == "__main__":
    try:
        main()
    except MissingLive as e:
        print(f"MISSING LIVE EVIDENCE: {e}", file=sys.stderr)
        sys.exit(3)
    except (ValueError, OSError, KeyError, RuntimeError, TypeError, subprocess.SubprocessError) as e:
        sys.exit(f"FAILED: {e}")
