---
name: secret-guard
description: Scans staged changes or files for leaked API keys, tokens, private keys and passwords before commit or push. Use whenever the user is about to commit, push, open a PR or share code, mentions .env or credentials, or asks "is this safe to commit".
---

# Secret Guard

Run before committing (path relative to this skill folder):

```
python scripts/scan_secrets.py --staged        # added lines in staged changes (default)
python scripts/scan_secrets.py --paths src .env.local
```

Exit code 1 means findings. Output shows file, line and rule only; secret values are masked. On findings: stop, tell the user which files and lines, and suggest removing the value, rotating the credential, and moving it to an untracked env file. Never print a secret value. Never run `git commit` or `git push` while findings exist.

For an automatic pre-commit hook, see `references/pre-commit-hook.md`. Pattern matching can miss things and can flag harmless strings; treat results as a safety net, not a guarantee.
