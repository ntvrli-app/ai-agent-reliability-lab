"""Restricted teaching checker. Links use plain POSIX paths, optionally #id."""
import argparse
import json
import re
from pathlib import Path

LINK = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def resolve(source, path, root):
    """Starter supports root-level files only. Reject traversal outside root."""
    candidate = (root / path).resolve()
    return candidate if candidate.is_relative_to(root) else None


def anchors(text):
    """Collect unique IDs for nonempty ATX headings in document order."""
    used = set()
    next_suffix = {}
    for line in text.splitlines():
        heading = re.match(r"#{1,6}\s+(.*)", line)
        if not heading:
            continue
        title = re.sub(r"\s+#+\s*$", "", heading.group(1))
        cleaned = re.sub(r"[^\w\s-]", "", title.lower())
        base = "-".join(cleaned.split())
        if not base:
            continue

        slug = base
        suffix = next_suffix.get(base, 1)
        while slug in used:
            slug = f"{base}-{suffix}"
            suffix += 1
        next_suffix[base] = suffix
        used.add(slug)
    return used


def export(rows, root):
    """Starter leaks the checkout path."""
    return json.dumps(rows)


def scan(root):
    rows = []
    for src in sorted(root.rglob("*.md"), reverse=True):
        for n, line in enumerate(src.read_text(encoding="utf8").splitlines(), 1):
            for target in LINK.findall(line):
                path, sep, fragment = target.partition("#")
                dest = resolve(src, path, root) if path else src
                if dest is None or not dest.is_file():
                    reason = "missing-file"
                elif fragment and fragment not in anchors(dest.read_text(encoding="utf8")):
                    reason = "missing-anchor"
                else:
                    continue
                rows.append(dict(source=str(src), line=n, target=target, reason=reason))
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("root", type=Path)
    cli.add_argument("--json", action="store_true")
    args = cli.parse_args()
    root = args.root.resolve()
    rows = scan(root)
    if args.json:
        print(export(rows, root))
    else:
        for row in rows:
            print(Path(row["source"]).relative_to(root).as_posix(), row["line"],
                  row["target"], row["reason"], sep="\t")
    raise SystemExit(1 if rows else 0)
