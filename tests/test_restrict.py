"""Opt in with LAB_TEST_RESTRICT=1 on a host configured for live scoring."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch


@unittest.skipUnless(os.environ.get("LAB_TEST_RESTRICT") == "1", "live isolation test")
class RestrictionTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.script = Path(tmp.name) / "checker source.py"
        self.site = Path(tmp.name) / "-site café"
        self.site.mkdir()

    def test_checker_permissions(self):
        from lab.restrict import run

        (self.site / "sub").mkdir()
        page = self.site / "page"
        page.write_bytes(b"sample")
        (self.site / "sub" / "link").symlink_to("../page")
        (self.site.parent / "outside").write_bytes(b"test")
        (self.site / "hidden").symlink_to("../outside")
        self.script.write_text("""
import errno, os, socket, sys
from pathlib import Path

site = Path(sys.argv[1])
assert sys.argv == ["/work/checker.py", "/work/-site café", "--flag"]
assert sys.flags.isolated and sys.dont_write_bytecode
assert "LAB_FAKE_SECRET" not in os.environ
assert not Path("/proc").exists() and not Path("/etc").exists()
assert sys.stdin.read() == ""
assert (site / "sub/link").read_bytes() == b"sample"
assert not (site / "hidden").exists()
for path in [site / "sub/link", Path(__file__), site.parent / "new"]:
    try:
        path.write_bytes(b"change")
    except OSError as exc:
        assert exc.errno in {errno.EROFS, errno.EACCES, errno.EPERM}
    else:
        raise AssertionError(path)
for action in [socket.socket, lambda: socket.socket(socket.AF_UNIX), os.fork]:
    try:
        action()
    except PermissionError:
        pass
    else:
        raise AssertionError(action)
print("ok")
""", encoding="utf-8")
        with patch.dict(os.environ, LAB_FAKE_SECRET="sample"):
            result = run(self.script, self.site, ["--flag"])
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout, b"ok\n")
        self.assertEqual(page.read_bytes(), b"sample")

    def test_oversized_output_fails(self):
        from lab.restrict import run

        for fd in (1, 2):
            self.script.write_text(f"import os\nos.write({fd}, b'x' * 1000000)")
            result = run(self.script, self.site, [])
            self.assertNotEqual(result.returncode, 0)
            self.assertEqual(result.stdout, b"")
            self.assertIn(b"Output limit exceeded", result.stderr)
