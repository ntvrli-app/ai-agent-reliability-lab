#!/usr/bin/env python3
"""Check local inline Markdown links in a static POSIX directory tree."""

import argparse
import errno
import json
import os
from pathlib import Path
import re
import stat
import sys
from functools import cache
from urllib.parse import unquote

LINK = re.compile(r"\[[^\[\]]*\]\(([^()]*)\)")
EXTERNAL = re.compile(r"(?:[A-Za-z][A-Za-z0-9+.\-]*:|//)")
FENCE = re.compile(r" {0,3}(`{3,}|~{3,})(.*)")
HEADING = re.compile(r" {0,3}#{1,6}(?=\s)(.*)")
CLOSING_HASHES = re.compile(r"\s+#+\s*$")


def root_directory(name):
    """Reject symlinks in the root argument, including before any '..'."""
    path = Path(name)
    if not name:
        raise argparse.ArgumentTypeError("empty root")
    current = Path(".")
    for part in path.parts:
        current /= part
        if not stat.S_ISDIR(current.lstat().st_mode):
            raise argparse.ArgumentTypeError(f"not a real directory: {current}")
    return current


def exclusion(name):
    path = Path(name)
    if not name or path.is_absolute() or ".." in path.parts:
        raise argparse.ArgumentTypeError("expected a root-relative directory")
    return path


def sources(root, excluded):
    pending = [Path(".")]
    while pending:
        directory = pending.pop()
        if directory in excluded:
            continue
        with os.scandir(root / directory) as entries:
            for entry in entries:
                if entry.name == ".git":
                    continue
                relative = directory / entry.name
                if entry.is_dir(follow_symlinks=False):
                    pending.append(relative)
                elif entry.name.endswith(".md") and entry.is_file(follow_symlinks=False):
                    yield relative


def slug(text):
    cleaned = "".join(c for c in text.lower()
                      if c.isalnum() or c.isspace() or c in "-_")
    return "-".join(cleaned.split())


@cache
def document(path):
    """Collect IDs and links in one pass, ignoring everything inside fences."""
    ids, links = set(), []
    next_suffix = {}
    opening = None
    with path.open(encoding="utf-8") as stream:
        for number, line in enumerate(stream, 1):
            marker = FENCE.match(line)
            if opening:
                if marker and marker[1].startswith(opening) and not marker[2].strip():
                    opening = None
                continue
            if marker:
                opening = marker[1]
                continue

            heading = HEADING.match(line)
            if heading:
                base = slug(CLOSING_HASHES.sub("", heading[1]))
                if base:
                    candidate = base
                    suffix = next_suffix.get(base, 1)
                    while candidate in ids:
                        candidate = f"{base}-{suffix}"
                        suffix += 1
                    next_suffix[base] = suffix
                    ids.add(candidate)
            links.extend((number, match[1]) for match in LINK.finditer(line))
    return ids, links


def locate(root, source, path):
    """Walk decoded components in order so '..' cannot conceal a symlink."""
    if not path:
        return source, None
    if "\x00" in path:
        return None, "unsafe-path"
    relative = Path(".") if path.startswith("/") else source.parent
    parts = path.split("/")
    missing = False
    for index, part in enumerate(parts):
        if part in ("", "."):
            continue
        if part == "..":
            if not relative.parts:
                return None, "unsafe-path"
            relative = relative.parent
            continue

        relative /= part
        try:
            mode = (root / relative).lstat().st_mode
        except OSError as error:
            if error.errno not in (errno.ENOENT, errno.ENOTDIR, errno.ENAMETOOLONG):
                raise
            # Continue checking for attempts to climb above the root.
            missing = True
            continue
        if stat.S_ISLNK(mode):
            return None, "unsafe-path"
        if index == len(parts) - 1 and stat.S_ISREG(mode) and not missing:
            return relative, None
        if not stat.S_ISDIR(mode):
            missing = True
    return None, "missing-file"


def diagnose(root, source, raw):
    target = raw.strip()
    if target.startswith("<") and target.endswith(">"):
        target = target[1:-1]
    if EXTERNAL.match(target):
        return None
    # Split before decoding so escaped '?' and '#' remain filename characters.
    location, _, fragment = target.partition("#")
    path = unquote(location.partition("?")[0], errors="surrogateescape")
    relative, error = locate(root, source, path)
    if error:
        return error
    if fragment and relative.name.endswith(".md"):
        ids, _ = document(root / relative)
        if unquote(fragment, errors="surrogateescape") not in ids:
            return "missing-anchor"
    return None


def check(root, excluded):
    rows = []
    for source in sorted(sources(root, excluded), key=Path.as_posix):
        _, links = document(root / source)
        for line, target in links:
            reason = diagnose(root, source, target)
            if reason:
                rows.append(dict(source=source.as_posix(), line=line,
                                 target=target, reason=reason))
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("root", metavar="ROOT", type=root_directory)
    parser.add_argument("--exclude", action="append", default=[], type=exclusion,
                        metavar="RELDIR", help="skip this source directory (repeatable)")
    parser.add_argument("--json", action="store_true", help="print compact JSON")
    try:
        args = parser.parse_args()
        rows = check(args.root, set(args.exclude))
    except (OSError, UnicodeError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(rows, sort_keys=True, ensure_ascii=True, separators=(",", ":")))
    else:
        for row in rows:
            print("{source}:{line}: {target}: {reason}".format(**row))
    return 1 if rows else 0


if __name__ == "__main__":
    sys.exit(main())
