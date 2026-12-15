#!/usr/bin/env python3
"""Compact repo snapshot (git status, diff stat, shallow tree) in one call.

Runs locally and costs zero model tokens. Standard library only.
Usage: python fast_context.py [PATH] [--depth N] [--max-files N] [--max-lines N]
"""
import argparse
import os
import subprocess
import sys

SKIP = {
    ".git", "node_modules", ".next", ".nuxt", "dist", "build", "out", "target",
    "__pycache__", ".venv", "venv", ".idea", ".vscode", ".cache", "coverage",
    ".turbo", ".gradle", ".pytest_cache", ".mypy_cache",
}


def git(args, cwd):
    """Run git, return stdout (stripped) or None if unavailable/failed."""
    try:
        r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True,
                           text=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode != 0:
        return None
    return r.stdout.strip()


def tree(root, depth, max_files, max_lines):
    root = os.path.abspath(root)
    lines = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP and not d.startswith(".git"))
        rel = os.path.relpath(cur, root)
        level = 0 if rel == "." else rel.count(os.sep) + 1
        if level >= depth:
            dirs[:] = []  # do not descend further
        files = sorted(files)
        shown = files[:max_files]
        extra = len(files) - len(shown)
        label = "." if rel == "." else rel.replace(os.sep, "/")
        entry = ", ".join(shown) + (" (+%d more)" % extra if extra > 0 else "")
        lines.append("%s/ -> %s" % (label, entry) if entry else "%s/" % label)
        if len(lines) >= max_lines:
            lines.append("... truncated at %d lines" % max_lines)
            break
    return lines


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--depth", type=int, default=2, help="directory depth (default 2)")
    p.add_argument("--max-files", type=int, default=15, help="files listed per dir")
    p.add_argument("--max-lines", type=int, default=120, help="cap on tree lines")
    a = p.parse_args(argv)

    if not os.path.isdir(a.path):
        print("error: not a directory: %s" % a.path, file=sys.stderr)
        return 2

    status = git(["status", "-s"], a.path)
    print("=== GIT STATUS ===")
    if status is None:
        print("(not a git repository or git not available)")
    else:
        print(status or "(clean)")
        print("\n=== DIFF STAT (unstaged + staged vs HEAD) ===")
        stat = git(["diff", "--stat", "HEAD"], a.path)
        if stat is None:  # e.g. no commits yet
            stat = git(["diff", "--stat"], a.path)
        print(stat or "(no changes)")

    print("\n=== PROJECT TREE (depth %d) ===" % a.depth)
    print("\n".join(tree(a.path, a.depth, a.max_files, a.max_lines)))
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # e.g. output piped to `head`
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
