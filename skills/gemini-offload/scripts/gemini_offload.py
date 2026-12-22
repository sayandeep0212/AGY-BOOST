#!/usr/bin/env python3
"""Run small jobs through the user's OWN Gemini API key (not the IDE plan quota).

Usage:
  gemini_offload.py check
  gemini_offload.py commit [--dry-run]       # message for STAGED changes; does not commit
  gemini_offload.py explain-diff [--dry-run]
  gemini_offload.py ask "question" [--dry-run]
Env: GEMINI_API_KEY (or GOOGLE_API_KEY), GEMINI_MODEL, GEMINI_API_BASE.
Standard library only. The key is sent in a header and is never printed.
"""
import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request

DEFAULT_MODEL = "gemini-flash-latest"
DEFAULT_BASE = "https://generativelanguage.googleapis.com"
SENSITIVE_GLOBS = (".env*", "*.env", "*.pem", "*.key")
NOISY_GLOBS = (
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml", "poetry.lock", "Cargo.lock",
    "uv.lock", "*.min.js", "*.map",
)
EXCLUDE_GLOBS = NOISY_GLOBS + SENSITIVE_GLOBS
EXCLUDES = [":(exclude,glob)**/%s" % g for g in EXCLUDE_GLOBS]

# Keep in sync with secret-guard/scripts/scan_secrets.py (skills stay self-contained).
REDACT = [
    ("private-key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?-----END [A-Z ]*PRIVATE KEY-----")),
    ("aws-access-key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b")),
    ("github-token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{36,}\b|\bgithub_pat_[A-Za-z0-9_]{22,}\b")),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b")),
    ("sk-style-key", re.compile(r"\bsk-[A-Za-z0-9_\-]{20,}\b")),
    ("stripe-live-key", re.compile(r"\b[rs]k_live_[0-9a-zA-Z]{16,}\b")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\b")),
]
URL_PW = re.compile(r"""(\b[a-z][a-z0-9+.\-]*://[^/\s:@'"]*:)([^/\s@'"]+)(?=@)""", re.I)
ASSIGN = re.compile(
    r"""(?ix)(\b[\w.\-]*(?:api[_-]?key|secret|token|passwd|password|private[_-]?key)[\w.\-]*
        ["']?\s*[:=]\s*['"]?)([^\s'"#,;]{8,})""")


def redact(text):
    counts = {}
    for name, rx in REDACT:
        text, n = rx.subn("[REDACTED]", text)
        if n:
            counts[name] = counts.get(name, 0) + n
    text, n = URL_PW.subn(lambda m: m.group(1) + "[REDACTED]", text)
    if n:
        counts["url-password"] = counts.get("url-password", 0) + n
    text, n = ASSIGN.subn(lambda m: m.group(1) + "[REDACTED]", text)
    if n:
        counts["hardcoded-credential-assignment"] = counts.get("hardcoded-credential-assignment", 0) + n
    return text, sum(counts.values()), counts


def get_key():
    return os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or ""


def inspect_staged_excludes():
    """Return (skipped_noisy, skipped_sensitive) staged paths matching EXCLUDE_GLOBS."""
    try:
        r = subprocess.run(
            ["git", "diff", "--staged", "--name-only"],
            capture_output=True, text=True, errors="replace", timeout=30)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return [], []
    if r.returncode != 0:
        return [], []
    noisy, sensitive = [], []
    for path in r.stdout.splitlines():
        base = os.path.basename(path.strip())
        if not base:
            continue
        if any(fnmatch.fnmatch(base, g) for g in SENSITIVE_GLOBS):
            sensitive.append(path.strip())
        elif any(fnmatch.fnmatch(base, g) for g in NOISY_GLOBS):
            noisy.append(path.strip())
    return noisy, sensitive


def staged_diff(max_chars):
    noisy, sensitive = inspect_staged_excludes()
    if sensitive:
        print("warning: staged sensitive file(s) excluded from API payload: %s" % ", ".join(sensitive),
              file=sys.stderr)
    if noisy:
        print("note: skipped %d lock/minified file(s): %s" % (len(noisy), ", ".join(noisy[:5])),
              file=sys.stderr)
    try:
        r = subprocess.run(
            ["git", "diff", "--staged", "--no-color", "--no-ext-diff", "--", "."] + EXCLUDES,
            capture_output=True, text=True, errors="replace", timeout=60)
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError) as e:
        raise RuntimeError("git not available: %s" % e)
    if r.returncode != 0:
        raise RuntimeError("git diff failed (not a git repository?): %s" % r.stderr.strip())
    diff = r.stdout
    if not diff.strip():
        raise RuntimeError("nothing staged (or only lock/env/key files). Run `git add` first.")
    if len(diff) > max_chars:
        print("note: staged diff truncated to %d of %d chars." % (max_chars, len(r.stdout)),
              file=sys.stderr)
        diff = diff[:max_chars] + "\n[diff truncated: %d of %d chars]" % (max_chars, len(r.stdout))
    return diff


def call_gemini(prompt, model, key, base, max_output, timeout=60):
    model = model.split("/")[-1]
    url = "%s/v1beta/models/%s:generateContent" % (base.rstrip("/"), urllib.parse.quote(model, safe="-._"))
    body = json.dumps({
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": max_output},
    }).encode("utf-8")
    req = urllib.request.Request(url, data=body, method="POST", headers={
        "Content-Type": "application/json", "x-goog-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = json.loads(e.read().decode("utf-8", "replace")).get("error", {}).get("message", "")
        except (ValueError, OSError):
            pass
        hint = {429: " (rate/quota limit on your API key)", 400: " (check model name and request)",
                403: " (check API key permissions)", 404: " (model not found: set GEMINI_MODEL)"}.get(e.code, "")
        raise RuntimeError(("Gemini API error %d%s: %s" % (e.code, hint, detail[:300])).replace(key, "***"))
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RuntimeError(("network/response error: %s" % e).replace(key, "***"))
    cands = data.get("candidates") or []
    parts = (cands[0].get("content", {}).get("parts", []) if cands else [])
    text = "".join(p.get("text", "") for p in parts).strip()
    if not text:
        why = (data.get("promptFeedback") or {}).get("blockReason") or (cands[0].get("finishReason") if cands else "no candidates")
        raise RuntimeError("empty response (%s). Try again, raise --max-output, or use another model." % why)
    return text


def build_prompt(args):
    if args.cmd == "ask":
        q = " ".join(args.question)[:4000]
        return "Answer concisely (under 150 words). Question:\n" + q
    diff = staged_diff(args.max_chars)
    if args.cmd == "commit":
        return ("Write a concise Conventional Commits message for this staged git diff. "
                "Output only the message: subject line (max 72 chars), blank line, then at most "
                "4 short bullet points if needed. No code fences.\n\nDIFF:\n" + diff)
    return ("Explain this staged git diff in plain language: what changed, why it likely changed, "
            "and any risk. Max 8 bullets.\n\nDIFF:\n" + diff)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    for name in ("commit", "explain-diff", "ask"):
        s = sub.add_parser(name)
        if name == "ask":
            s.add_argument("question", nargs="+")
        s.add_argument("--dry-run", action="store_true", help="show what would be sent; no network")
        s.add_argument("--model", default=os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
        s.add_argument("--max-chars", type=int, default=12000, help="max diff chars sent")
        s.add_argument("--max-output", type=int, default=2048)
    a = p.parse_args(argv)

    key = get_key()
    base = os.environ.get("GEMINI_API_BASE", DEFAULT_BASE)
    if a.cmd == "check":
        print("API key: %s" % ("set (%d chars, hidden)" % len(key) if key else "NOT set (export GEMINI_API_KEY)"))
        print("Model:   %s" % os.environ.get("GEMINI_MODEL", DEFAULT_MODEL))
        print("Base:    %s" % base)
        return 0 if key else 2

    try:
        prompt, n, counts = redact(build_prompt(a))
    except RuntimeError as e:
        print("error: %s" % e, file=sys.stderr)
        return 2
    if n:
        detail = ", ".join("%s: %d" % (k, v) for k, v in sorted(counts.items()))
        print("note: redacted %d possible secret(s) before sending (%s)." % (n, detail), file=sys.stderr)
    if a.dry_run:
        print("[dry run] would send %d chars to model %s:\n" % (len(prompt), a.model))
        print(prompt)
        return 0
    if not key:
        print("error: GEMINI_API_KEY is not set. Nothing was sent.", file=sys.stderr)
        return 2
    try:
        print(call_gemini(prompt, a.model, key, base, a.max_output))
    except RuntimeError as e:
        print("error: %s" % e, file=sys.stderr)
        return 1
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
