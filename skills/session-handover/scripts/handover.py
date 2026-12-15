#!/usr/bin/env python3
"""Write or read HANDOFF.md so a long chat can be replaced by a fresh one.

Usage:
  python handover.py write --goal "..." --done "..." --next "..." [--file F] [--tried T] [--constraint C] [--verify V] [--note N] [--path HANDOFF.md]
  python handover.py read [--path HANDOFF.md]
Standard library only.
"""
import argparse
import datetime
import os
import subprocess
import sys


def git(args):
    try:
        r = subprocess.run(["git"] + args, capture_output=True, text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""
    return r.stdout.strip() if r.returncode == 0 else ""


def bullets(items, empty="(none)"):
    items = [i.strip() for i in (items or []) if i and i.strip()]
    return "\n".join("- " + i for i in items) if items else "- " + empty


def write(a):
    branch = git(["rev-parse", "--abbrev-ref", "HEAD"]) or "(no git)"
    changed = git(["status", "-s"]) or "(clean or no git)"
    sections = [
        "# Handoff",
        "",
        "_Saved: %s_" % datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
        "",
        "## Goal",
        a.goal.strip() or "(not stated)",
        "",
        "## Done",
        bullets(a.done),
        "",
        "## Tried and failed",
        bullets(a.tried),
        "",
        "## Next steps",
        bullets(a.next),
        "",
        "## Acceptance check",
        bullets(a.verify),
        "",
        "## Key files",
        bullets(a.file),
        "",
        "## Constraints",
        bullets(a.constraint),
        "",
        "## Notes / decisions / gotchas",
        bullets(a.note),
        "",
        "## Git state",
        "Branch: `%s`" % branch,
        "",
        "```",
        changed,
        "```",
        "",
    ]
    body = "\n".join(sections)
    d = os.path.dirname(os.path.abspath(a.path))
    os.makedirs(d, exist_ok=True)
    with open(a.path, "w", encoding="utf-8") as f:
        f.write(body)
    print("Wrote %s (%d lines). Start a new chat and say: Read %s and continue."
          % (a.path, body.count("\n"), os.path.basename(a.path)))
    return 0


def read(a):
    if not os.path.isfile(a.path):
        print("error: %s not found. Run `write` first." % a.path, file=sys.stderr)
        return 1
    with open(a.path, encoding="utf-8") as f:
        sys.stdout.write(f.read())
    return 0


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    w = sub.add_parser("write")
    w.add_argument("--goal", default="")
    w.add_argument("--done", action="append")
    w.add_argument("--tried", action="append", help="attempts already tried and why they failed")
    w.add_argument("--next", action="append")
    w.add_argument("--verify", action="append", help="acceptance check or test command")
    w.add_argument("--file", action="append")
    w.add_argument("--constraint", action="append", help="active constraints or do-not-touch rules")
    w.add_argument("--note", action="append")
    w.add_argument("--path", default="HANDOFF.md")
    w.set_defaults(fn=write)
    r = sub.add_parser("read")
    r.add_argument("--path", default="HANDOFF.md")
    r.set_defaults(fn=read)
    a = p.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # e.g. output piped to `head`
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
