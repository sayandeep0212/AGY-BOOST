#!/usr/bin/env python3
"""Scan staged changes or files for likely secrets. Values are never printed.

Usage:
  python scan_secrets.py [--staged]            # added lines in `git diff --staged` (default)
  python scan_secrets.py --paths FILE_OR_DIR ...
Exit codes: 0 clean, 1 findings, 2 error. Standard library only.
"""
import argparse
import os
import re
import subprocess
import sys

SKIP_DIRS = {".git", "node_modules", ".venv", "venv", "dist", "build", ".next",
             "__pycache__", "coverage", "target"}
MAX_BYTES = 1024 * 1024

RULES = [
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("sk-style-key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")),
    ("stripe-live-key", re.compile(r"\b[rs]k_live_[0-9a-zA-Z]{16,}\b")),
    ("private-key", re.compile(r"-----BEGIN (?:[A-Z]+ )*PRIVATE KEY-----")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
    ("url-password", re.compile(r"""\b[a-z][a-z0-9+.\-]*://[^/\s:@'"]+:([^/\s@'"]+)@""", re.I)),
]
ASSIGN = re.compile(
    r"""(?ix)\b[\w.\-]*(?:api[_-]?key|secret|token|passwd|password|private[_-]?key)[\w.\-]*
        ["']?\s*[:=]\s*['"]?([^\s'"#,;]{8,})""")
PLACEHOLDER = re.compile(
    r"(?i)^(?:\$|\{\{|<|%|os\.|process\.|env[.\[(]|getenv|"
    r"(?:your[_-].*|example.*|changeme|xxx+|none|null|true|false|undefined|config|settings)$)")


def looks_placeholder(value):
    return bool(PLACEHOLDER.match(value)) or value.startswith(("os.", "process.", "env."))


def scan_text(text):
    """Return list of (line_number, rule_name) for one blob of text."""
    out = []
    for i, line in enumerate(text.splitlines(), 1):
        out.extend((i, n) for n, rx in RULES if rx.search(line))
        m = ASSIGN.search(line)
        if m and not looks_placeholder(m.group(1)):
            out.append((i, "hardcoded-credential-assignment"))
    return out


def staged_findings():
    try:
        r = subprocess.run(
            ["git", "diff", "--staged", "--unified=0", "--no-color", "--no-ext-diff"],
            capture_output=True, text=True, errors="replace", timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError("git not available: %s" % e)
    if r.returncode != 0:
        raise RuntimeError("git diff failed (not a git repository?): %s" % r.stderr.strip())
    findings, path, lineno = [], None, 0
    for raw in r.stdout.splitlines():
        if raw.startswith("+++ "):
            path = None if raw.endswith("/dev/null") else raw[4:].split("\t")[0]
            if path and path.startswith("b/"):
                path = path[2:]
        elif raw.startswith("@@"):
            m = re.match(r"@@ -\d+(?:,\d+)? \+(\d+)", raw)
            lineno = int(m.group(1)) if m else 0
        elif raw.startswith("+") and path:
            for _, rule in scan_text(raw[1:]):
                findings.append((path, lineno, rule))
            lineno += 1
    return findings


def iter_files(paths):
    for p in paths:
        if os.path.isfile(p):
            yield p
        elif os.path.isdir(p):
            for cur, dirs, files in os.walk(p):
                dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
                for f in files:
                    yield os.path.join(cur, f)
        else:
            print("warning: not found: %s" % p, file=sys.stderr)


def path_findings(paths):
    findings = []
    for fp in iter_files(paths):
        try:
            if os.path.getsize(fp) > MAX_BYTES:
                continue
            with open(fp, "rb") as f:
                data = f.read()
        except OSError:
            continue
        if b"\x00" in data[:2048]:
            continue
        for lineno, rule in scan_text(data.decode("utf-8", errors="replace")):
            findings.append((fp.replace(os.sep, "/"), lineno, rule))
    return findings


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--staged", action="store_true", help="scan staged changes (default)")
    p.add_argument("--paths", nargs="+", help="scan these files/directories instead")
    a = p.parse_args(argv)
    try:
        findings = path_findings(a.paths) if a.paths else staged_findings()
    except RuntimeError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if not findings:
        print("secret-guard: no findings.")
        return 0
    print("secret-guard: %d possible secret(s) found (values hidden):" % len(findings))
    for path, line, rule in findings:
        print("  %s:%d  %s" % (path, line, rule))
    print("Remove the value, rotate the credential, and keep it in an untracked env file.")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except BrokenPipeError:  # e.g. output piped to `head`
        try:
            os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        except (OSError, ValueError):
            pass
        sys.exit(0)
