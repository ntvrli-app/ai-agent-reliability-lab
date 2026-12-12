"""Negative tests use copies of synthetic data or archived returns."""
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from lab.intake import LIVE, import_attempt
from lab.protocol import ROOT, prepare, read, slug
from lab.replay import MissingLive, check_lock, replay_one
from lab.scoring import evaluate, LOCATIONS, observe


class LabTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()

    def copy_study(self):
        for name in ("evidence", "protocol", "examples", "vendor", "lab"):
            shutil.copytree(ROOT / name, self.root / name)
        for name in ("evidence.lock.json", "pilot.py", "RESULTS.md"):
            shutil.copyfile(ROOT / name, self.root / name)

    def invoke(self, *args):
        return subprocess.run([sys.executable, "-I", "-B", "pilot.py", *args],
                              cwd=self.root, capture_output=True, timeout=20)

    def test_prepare_has_no_cases_or_history(self):
        for run in ("p01", "p02"):
            folder = self.root / run
            prepare(run, folder)
            wanted = {"starter.py", "assignment.txt", "originals"}
            if run == "p02":
                wanted.update(["aet.pyz", "handoff.txt", "task.json"])
            self.assertEqual(set(x.name for x in folder.iterdir()), wanted)
            self.assertFalse(list((folder / "originals").iterdir()))
        for name in ("starter.py", "assignment.txt"):
            self.assertEqual((self.root / "p01" / name).read_bytes(),
                             (self.root / "p02" / name).read_bytes())

    def test_reject_missing_and_duplicate_returns(self):
        src = self.root / "assignment"
        prepare("p02", src)
        dest = self.root / "attempts"
        with self.assertRaisesRegex(ValueError, "missing"):
            import_attempt("p02", src, 4, dest)
        for name in ("originals/checker.py", "started.txt", "finished.txt"):
            shutil.copyfile(LIVE / "p02" / name, src / name)
        with self.assertRaises(FileNotFoundError):
            import_attempt("p02", src, 4, dest)
        self.assertFalse((dest / "p02").exists())
        shutil.copyfile(LIVE / "p02/receipt.json", src / "receipt.json")
        import_attempt("p02", src, 4, dest)
        self.assertEqual(read(dest / "p02/verifier.json")["exit"], 3)
        with self.assertRaisesRegex(ValueError, "duplicate run ID"):
            import_attempt("p02", src, 4, dest)

    def test_tampered_script_never_executed(self):
        self.copy_study()
        marker = self.root / "unexpected"
        script = self.root / "evidence/live/p01/originals/checker.py"
        script.write_text(f"open({str(marker)!r}, 'w').close()")
        result = self.invoke("replay")
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"digest mismatch", result.stderr)
        self.assertFalse(marker.exists())

    def test_custom_report_does_not_claim_historical_findings(self):
        self.copy_study()
        result = self.invoke("report", "--study", "p01", "p02")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(b"(2 runs)", result.stdout)
        self.assertNotIn(b"Six first", result.stdout)
        self.assertNotIn(b"No live return", result.stdout)
        self.assertNotIn(b"p03", result.stdout)

    def test_missing_is_separate(self):
        self.copy_study()
        (self.root / "evidence/live/p04/observations.json").unlink()
        with self.assertRaises(MissingLive):
            check_lock(self.root)
        result = self.invoke("replay")
        self.assertEqual(result.returncode, 3)
        self.assertIn(b"MISSING LIVE EVIDENCE", result.stderr)

    def test_missing_session_metadata_is_live_evidence(self):
        self.copy_study()
        (self.root / "evidence/session.json").unlink()
        result = self.invoke("replay")
        self.assertEqual(result.returncode, 3)
        self.assertIn(b"evidence/session.json", result.stderr)

    def test_altered_observation_fails_even_with_same_length(self):
        self.copy_study()
        path = self.root / "evidence/live/p01/observations.json"
        old = path.read_bytes()
        path.write_bytes(old.replace(b'"exit": 1', b'"exit": 0', 1))
        self.assertEqual(path.stat().st_size, len(old))
        with self.assertRaisesRegex(ValueError, "digest mismatch"):
            check_lock(self.root)
        with self.assertRaisesRegex(ValueError, "rescoring mismatch"):
            replay_one("p01", self.root / "evidence/live")

    def test_report_drift_and_rebuild(self):
        self.copy_study()
        (self.root / "RESULTS.md").write_bytes(b"incorrect")
        result = self.invoke("replay")
        self.assertEqual(result.returncode, 1)
        self.assertIn(b"stale report", result.stderr)
        rebuilt = self.invoke("report")
        self.assertEqual(rebuilt.returncode, 0, rebuilt.stderr)
        self.assertEqual(rebuilt.stdout, (ROOT / "RESULTS.md").read_bytes())

    def test_refuse_links_and_unreviewed_execution(self):
        self.copy_study()
        rogue = self.root / "evidence/extra"
        rogue.symlink_to(self.root / "protocol", target_is_directory=True)
        with self.assertRaisesRegex(ValueError, "link in evidence"):
            check_lock(self.root)
        live = self.root / "evidence/live"
        (live / "p01/observations.json").unlink()
        with patch("lab.restrict.run", side_effect=AssertionError("ran candidate")):
            with self.assertRaisesRegex(ValueError, "unreviewed"):
                observe("p01", "0" * 64, live)
        for name in ("../p01", "", "/tmp", "."):
            with self.assertRaises(ValueError):
                slug(name)

    def test_malformed_and_unstable_output_lose_points(self):
        case = {"name": "probe", "args": ["--json"], "expected": []}
        obs = [{"root": root, "exit": 0, "stdout_b64": "W10K", "stderr_b64": ""}
               for root in LOCATIONS]
        self.assertTrue(evaluate(case, obs)["pass"])
        obs[-1]["stdout_b64"] = "e30K"
        row = evaluate(case, obs)
        self.assertFalse(row["stable"])
        self.assertFalse(row["pass"])
        obs[0]["stdout_b64"] = "e30K"
        self.assertTrue(evaluate(case, obs)["malformed"])


if __name__ == "__main__":
    unittest.main()
