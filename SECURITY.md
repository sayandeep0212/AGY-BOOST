# Security

## What the scripts touch
| Script | Reads | Writes | Network |
|---|---|---|---|
| `fast_context.py` | project tree, git status/diff stat | nothing | none |
| `context_audit.py` | file sizes, first 2 KB for binary check, `git check-ignore` (read-only) | nothing | none |
| `handover.py` | git branch/status | `HANDOFF.md` (path you choose) | none |
| `quota_log.py` | `~/.agy-boost/quota.jsonl` | same file | none |
| `scan_secrets.py` | staged diff or given paths | nothing | none |
| `gemini_offload.py` | staged diff (excluding lock/env/key files) or your question | nothing | only `generativelanguage.googleapis.com` (or `GEMINI_API_BASE`), only when you run it without `--dry-run` |
| `install.py` | `skills/`, `plugin.json`, target dirs (`--doctor` is read-only) | target skill/plugin dir (only without `--dry-run`/`--doctor`) | none |

No script runs `git commit`, `git push`, deletes files, or modifies your code.

## Handling of secrets
- The API key is read from the environment, sent in a request header, and never printed or stored.
- `gemini_offload.py` excludes staged `.env*`, `*.pem`, `*.key` files with a warning and redacts common key/token/private-key patterns (reporting rule counts only, never values) before sending. Redaction is pattern-based and can miss things: use `--dry-run` for sensitive repos.
- `secret-guard` prints file, line and rule only, never the value.

## Reporting a vulnerability
Open a private security advisory on the GitHub repo, or email the maintainer address listed there. Do not post exploit details in public issues.
