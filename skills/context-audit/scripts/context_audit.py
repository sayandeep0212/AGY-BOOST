#!/usr/bin/env python3
"""Find files that bloat agent context and suggest ignore patterns.

Token estimate is rough: bytes / 4. Standard library only.
Usage: python context_audit.py [PATH] [--top N] [--min-kb N]
"""
import argparse
import os
import subprocess
import sys

SKIP_DIRS = {
    ".git", "node_modules", ".next", ".nuxt", "dist", "build", "out", "target",
    "__pycache__", ".venv", "venv", ".idea", ".vscode", ".cache", "coverage",
    ".turbo", ".gradle",
}
LOCKFILES = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock",
    "Cargo.lock", "Gemfile.lock", "composer.lock", "go.sum", "uv.lock",
}
BINARY_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".ico", ".pdf", ".zip", ".gz",
    ".tar", ".mp4", ".mov", ".mp3", ".woff", ".woff2", ".ttf", ".eot", ".so",
    ".dll", ".exe", ".bin", ".class", ".jar", ".pyc", ".sqlite", ".db",
}


def classify(name, path):
    low = name.lower()
    ext = os.path.splitext(low)[1]
    if name in LOCKFILES:
        return "lockfile"
    if ext in BINARY_EXT:
        return "binary"
    if low.endswith((".min.js", ".min.css", ".map")):
        return "minified"
    if ext in {".csv", ".tsv", ".jsonl", ".ndjson", ".sql", ".log"}:
        return "data/log"
    try:
        with open(path, "rb") as f:
            if b"\x00" in f.read(2048):
                return "binary"
    except OSError:
        return "unreadable"
    return "text"


def git_ignored_set(root, rel_paths):
    """Return set of rel_paths ignored by git, or None if not in a git repo."""
    if not rel_paths:
        return set()
    try:
        chk = subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], cwd=root,
                             capture_output=True, text=True, timeout=10)
        if chk.returncode != 0:
            return None
        r = subprocess.run(["git", "check-ignore", "-z", "--stdin"], cwd=root,
                           input=("\0".join(rel_paths) + "\0").encode("utf-8"),
                           capture_output=True, timeout=20)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    if r.returncode not in (0, 1):
        return None
    out = r.stdout.decode("utf-8", errors="replace")
    return {p.replace("\\", "/") for p in out.split("\0") if p}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("path", nargs="?", default=".")
    p.add_argument("--top", type=int, default=15)
    p.add_argument("--min-kb", type=float, default=20.0, help="ignore files smaller than this")
    a = p.parse_args(argv)

    root = os.path.abspath(a.path)
    if not os.path.isdir(root):
        print("error: not a directory: %s" % a.path, file=sys.stderr)
        return 2

    rows, total_text, dir_sizes = [], 0, {}
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for name in files:
            path = os.path.join(cur, name)
            try:
                size = os.path.getsize(path)
            except OSError:
                continue
            kind = classify(name, path)
            rel = os.path.relpath(path, root).replace(os.sep, "/")
            if kind == "text":
                total_text += size
            top = rel.split("/")[0] if "/" in rel else "."
            dir_sizes[top] = dir_sizes.get(top, 0) + size
            if size >= a.min_kb * 1024:
                rows.append((size, rel, kind))

    rows.sort(reverse=True)
    top_rows = rows[: a.top]
    ignored = git_ignored_set(root, [r[1] for r in rows])

    print("Scanned: %s" % root)
    print("Text files total: ~%d KB (~%d tokens if all were read; rough)\n"
          % (total_text // 1024, total_text // 4))
    print("=== LARGEST FILES (>= %g KB) ===" % a.min_kb)
    if not top_rows:
        print("(none)")
    for size, rel, kind in top_rows:
        ig_tag = ""
        if ignored is not None:
            ig_tag = " [git-ignored]" if rel in ignored else " [unignored]"
        print("%8.1f KB  ~%7d tok  [%s]%s  %s" % (size / 1024, size // 4, kind, ig_tag, rel))

    print("\n=== LARGEST TOP-LEVEL ENTRIES ===")
    for name, size in sorted(dir_sizes.items(), key=lambda kv: -kv[1])[:8]:
        print("%8.1f KB  %s" % (size / 1024, name))

    suggest = sorted({
        r[1] for r in rows
        if r[2] in ("lockfile", "minified", "binary", "data/log")
        and (ignored is None or r[1] not in ignored)
    })
    print("\n=== SUGGESTED AI-CONTEXT IGNORE PATTERNS ===")
    base = ["node_modules/", "dist/", "build/", ".next/", "coverage/", "*.min.js", "*.map"]
    for pat in base + suggest[:10]:
        print(pat)
    print("\nNote: exclude lockfiles from AI context, not necessarily from git.")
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
