"""Work with the sealed pilot, or collect another run in a separate study copy."""
import argparse
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lab.intake import LIVE, import_attempt
from lab.protocol import encode, freeze, prepare, slug
from lab.replay import MissingLive, replay, replay_one
from lab.report import render
from lab.scoring import observe, score


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    subs.add_parser("freeze").add_argument("task", type=slug)
    for name in ("prepare", "import", "observe", "score", "replay", "report"):
        cmd = subs.add_parser(name)
        if name not in ("report", "replay"):
            cmd.add_argument("run", type=slug)
        if name == "replay":
            cmd.add_argument("run", type=slug, nargs="?")
        if name in ("prepare", "import"):
            cmd.add_argument("directory", type=Path)
        if name == "import":
            cmd.add_argument("--calls", type=int, required=True)
        if name == "observe":
            cmd.add_argument("--inspected-sha256", required=True)
        if name == "report":
            cmd.add_argument("--study", nargs="+", type=slug, help="explicit new study IDs")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare(args.run, args.directory)
    elif args.action == "freeze":
        freeze(args.task)
    elif args.action == "import":
        import_attempt(args.run, args.directory, args.calls)
    elif args.action == "observe":
        row = observe(args.run, args.inspected_sha256)
        with (LIVE / args.run / "score.json").open("xb") as f:
            f.write(encode(row))
    elif args.action == "score":
        sys.stdout.buffer.write(encode(score(args.run)))
    elif args.action == "replay":
        rows = replay()
        if args.run:
            selected = next((r for r in rows if r["run"] == args.run), None)
            if selected is None:
                raise ValueError("unknown run")
            sys.stdout.buffer.write(encode(selected))
        else:
            print(f"{len(rows)} live attempts, product handoff and 6 synthetic controls verified")
    elif args.action == "report":
        if args.study:
            if len(set(args.study)) != len(args.study):
                raise ValueError("duplicate run ID")
            rows = [replay_one(run) for run in args.study]
        else:
            rows = replay(compare=False)
        sys.stdout.buffer.write(render(rows).encode())


if __name__ == "__main__":
    try:
        main()
    except MissingLive as e:
        print(f"MISSING LIVE EVIDENCE: {e}", file=sys.stderr)
        sys.exit(3)
    except (OSError, KeyError, TypeError, ValueError, RuntimeError, subprocess.SubprocessError) as e:
        sys.exit(f"Lab check failed: {e}")
