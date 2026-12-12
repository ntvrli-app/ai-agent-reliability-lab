"""Offline CLI tests for the integrated checker, using only local fixtures."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROJECT = Path(__file__).resolve().parents[1]
CHECKER = PROJECT / "checker.py"
EXAMPLES = PROJECT / "examples"


class CheckerTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name).resolve()
        self.site = self.work / "site café"
        self.site.mkdir()

    def page(self, name, content):
        path = self.site / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def invoke(self, *args):
        return subprocess.run(
            [sys.executable, "-I", "-B", CHECKER, *args],
            cwd=self.work, stdin=subprocess.DEVNULL, capture_output=True, timeout=5,
        )

    def assert_report(self, expected, *options, root=None):
        rows = [
            dict(source=source, line=line, target=target, reason=reason)
            for source, line, target, reason in expected
        ]
        output = json.dumps(rows, sort_keys=True, ensure_ascii=True, separators=(",", ":"))
        result = self.invoke(root or self.site, "--json", *options)
        self.assertEqual(result.returncode, 1 if rows else 0, result.stderr)
        self.assertEqual(result.stdout, (output + "\n").encode("ascii"))

    def test_supplied_examples(self):
        self.assert_report([], root=EXAMPLES / "site")
        self.assert_report([
            ("index.md", 3, "missing.md", "missing-file"),
            ("index.md", 4, "#welcom", "missing-anchor"),
        ], root=EXAMPLES / "broken")

    def test_text_includes_source_line_target_and_reason(self):
        result = self.invoke(EXAMPLES / "broken")
        self.assertEqual(result.returncode, 1, result.stderr)
        lines = result.stdout.decode("utf-8").splitlines()
        self.assertEqual(len(lines), 2)
        for line, number, target, reason in [
            (lines[0], 3, "missing.md", "missing-file"),
            (lines[1], 4, "#welcom", "missing-anchor"),
        ]:
            self.assertIn("index.md", line)
            self.assertRegex(line, rf"\b{number}\b")
            self.assertIn(target, line)
            self.assertIn(reason, line)

    def test_canonical_json_and_order_are_independent_of_root(self):
        self.page("é.md", "[unicode](迷子.md)\n")
        self.page("a/b.md", "[one](z) [two](a) [again](z)\n\n[three](#gone)\n")
        # POSIX strings sort '.' before '/', unlike tuples of path components.
        self.page("a.md", "[first](un%20known?x=1#fragment)\n")
        rows = [
            ("a.md", 1, "un%20known?x=1#fragment", "missing-file"),
            ("a/b.md", 1, "z", "missing-file"),
            ("a/b.md", 1, "a", "missing-file"),
            ("a/b.md", 1, "z", "missing-file"),
            ("a/b.md", 3, "#gone", "missing-anchor"),
            ("é.md", 1, "迷子.md", "missing-file"),
        ]
        self.assert_report(rows)
        self.assert_report(rows)
        moved = self.site.rename(self.work / "renamed")
        self.assert_report(rows, root=moved.name)

    def test_decoding_queries_root_relative_and_fragment_only(self):
        self.page("a b#c?.md", "# Héllo, world!\n")
        self.page("docs/a%20b.md", "# Literal\n")
        self.page("asset.txt", "No anchors here\n")
        self.page("docs/index.md", (
            "# Local\n"
            "[relative](../a%20b%23c%3F.md?unused=1#h%C3%A9llo-world)\n"
            "[absolute](/a%20b%23c%3F.md#héllo-world)\n"
            "[literal](a%2520b.md#literal) [asset](/asset.txt#ignored)\n"
            "[self](#%6cocal) [query](?x=ignored#local) [empty](#)\n"
            "[twice](#%256cocal) [exact](#Local)\n"
            "[typo](/a%20b%23c%3F.md?x=1#typo)\n"
        ))
        self.assert_report([
            ("docs/index.md", 6, "#%256cocal", "missing-anchor"),
            ("docs/index.md", 6, "#Local", "missing-anchor"),
            ("docs/index.md", 7, "/a%20b%23c%3F.md?x=1#typo", "missing-anchor"),
        ])

    def test_external_schemes_and_protocol_relative_links_are_ignored(self):
        self.page("index.md", (
            "[web](https://example.invalid/path) [mail](mailto:a@example.invalid)\n"
            "[other](A1+z.-:unknown) [cdn](//example.invalid/path)\n"
            "[local](absent.md)\n"
        ))
        self.assert_report([("index.md", 3, "absent.md", "missing-file")])

    def test_dot_git_and_repeatable_directory_exclusions_are_scoped(self):
        for skipped in [".git", "sub/.git", "build", "sub/drafts"]:
            self.page(f"{skipped}/bad.md", "").write_bytes(b"\xff")
        self.page("build-more/index.md", "[a](one)\n")
        self.page("drafts/index.md", "[b](two)\n")
        self.page("sub/build/index.md", "[c](three)\n")
        self.page("notes.txt", "[unscanned](four)\n")
        self.assert_report([
            ("build-more/index.md", 1, "one", "missing-file"),
            ("drafts/index.md", 1, "two", "missing-file"),
            ("sub/build/index.md", 1, "three", "missing-file"),
        ], "--exclude", "build", "--exclude", "sub/drafts")

    def test_escape_attempts_even_after_decoding_or_reentry(self):
        (self.work / "outside.md").write_text("# Outside\n", encoding="utf-8")
        self.page("ok.md", "# OK\n")
        self.page("docs/%2e%2e/literal.md", "# Here\n")
        self.page("docs/index.md", (
            "[up](../ok.md) [encoded](%2e%2e%2Fok.md#ok)\n"
            "[once](%252e%252e/literal.md)\n"
            "[outside](../../outside.md) [root](/%2e%2E/outside.md)\n"
            "[escaped](..%2f%2E.%2Foutside.md) [missing](missing/../../../other)\n"
            "[return](/../site%20caf%C3%A9/ok.md)\n"
        ))
        self.assert_report([
            ("docs/index.md", 3, "../../outside.md", "unsafe-path"),
            ("docs/index.md", 3, "/%2e%2E/outside.md", "unsafe-path"),
            ("docs/index.md", 4, "..%2f%2E.%2Foutside.md", "unsafe-path"),
            ("docs/index.md", 4, "missing/../../../other", "unsafe-path"),
            ("docs/index.md", 5, "/../site%20caf%C3%A9/ok.md", "unsafe-path"),
        ])

    def test_skip_symlink_sources_and_reject_symlink_targets(self):
        self.page("real/file.md", "# Good\n")
        outside = self.work / "outside"
        outside.mkdir()
        (outside / "bad.md").write_bytes(b"\xff")
        (self.site / "external").symlink_to(outside)
        (self.site / "alias.md").symlink_to(outside / "bad.md")
        (self.site / "internal").symlink_to("real")
        (self.site / "shortcut.md").symlink_to("real/file.md")
        (self.site / "dangling").symlink_to("missing")
        self.page("index.md", (
            "[regular](real/file.md#good) [file](shortcut.md) [dangling](dangling)\n"
            "[inside](internal%2Ffile.md) [outside](external/bad.md#x)\n"
            "[cancelled](internal/../index.md) [source](alias.md)\n"
        ))
        self.assert_report([
            ("index.md", 1, "shortcut.md", "unsafe-path"),
            ("index.md", 1, "dangling", "unsafe-path"),
            ("index.md", 2, "internal%2Ffile.md", "unsafe-path"),
            ("index.md", 2, "external/bad.md#x", "unsafe-path"),
            ("index.md", 3, "internal/../index.md", "unsafe-path"),
            ("index.md", 3, "alias.md", "unsafe-path"),
        ])

    def test_regular_files_only_and_do_not_open_fifos(self):
        os.mkfifo(self.site / "pipe.md")
        (self.site / "folder").mkdir()
        self.page("index.md", (
            "[fifo](pipe.md#header) [dir](folder) [root](/)\n"
            "[child](index.md/child) [trailing](index.md/)\n"
        ))
        self.assert_report([
            ("index.md", 1, "pipe.md#header", "missing-file"),
            ("index.md", 1, "folder", "missing-file"),
            ("index.md", 1, "/", "missing-file"),
            ("index.md", 2, "index.md/child", "missing-file"),
            ("index.md", 2, "index.md/", "missing-file"),
        ])

    def test_atx_unicode_punctuation_whitespace_and_heading_levels(self):
        self.page("index.md", (
            "# Café,   déjà\tVU! 中文_A-2 ###\n"
            "######\tEnd.of!line ##\n"
            "####### Too many\n"
            "#NoSpace\n"
            "[normalized](#café-déjà-vu-中文_a-2) [six](#endofline)\n"
            "[seven](#too-many) [invalid](#nospace) [case](#Endofline)\n"
        ))
        self.assert_report([
            ("index.md", 6, "#too-many", "missing-anchor"),
            ("index.md", 6, "#nospace", "missing-anchor"),
            ("index.md", 6, "#Endofline", "missing-anchor"),
        ])

    def test_duplicate_ids_skip_collisions_and_reset_per_document(self):
        self.page("other.md", "# Topic\n")
        self.page("index.md", (
            "# Topic-1\n## Topic\n### TOPIC!\n#### Topic-3\n##### Topic\n"
            "[base](#topic) [one](#topic-1) [two](#topic-2)\n"
            "[three](#topic-3) [four](#topic-4) [other](other.md#topic)\n"
            "[five](#topic-5) [other duplicate](other.md#topic-1)\n"
        ))
        self.assert_report([
            ("index.md", 8, "#topic-5", "missing-anchor"),
            ("index.md", 8, "other.md#topic-1", "missing-anchor"),
        ])

    def test_fence_character_length_indent_and_unclosed_fences(self):
        self.page("index.md", (
            "   ~~~~lang\n# Hidden\n````\n[a](skip)\n~~~\n[b](skip)\n"
            "   ~~~~~  \n# Visible\n[visible](#visible) [hidden](#hidden)\n"
            "```python\n# Visible\n``` text\n[c](skip)\n```\n"
            "[duplicate](#visible-1)\n"
            "    ~~~\n[not fenced](lost)\n"
            "~~\n[too short](gone)\n"
            "```\n[unclosed](skip)\n"
        ))
        self.assert_report([
            ("index.md", 9, "#hidden", "missing-anchor"),
            ("index.md", 15, "#visible-1", "missing-anchor"),
            ("index.md", 17, "lost", "missing-file"),
            ("index.md", 19, "gone", "missing-file"),
        ])

    def test_usage_and_read_errors(self):
        file = self.page("index.md", "[missing](gone)\n")
        alias = self.work / "symlink"
        alias.symlink_to(self.site)
        for args in [
            (), (self.work / "absent",), (file,), (alias,), (self.site, "--bogus"),
            (self.site, "--exclude"), (self.site, "--exclude", "../outside"),
            (self.site, "--exclude", self.work),
        ]:
            with self.subTest(args=args):
                result = self.invoke(*args)
                self.assertEqual(result.returncode, 2, result.stderr)
        self.page("z.md", "").write_bytes(b"\xff")
        result = self.invoke(self.site, "--json")
        self.assertEqual(result.returncode, 2, result.stderr)


if __name__ == "__main__":
    unittest.main()
