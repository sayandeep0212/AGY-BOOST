---
name: gemini-offload
description: Sends small, self-contained jobs (commit messages, staged diff explanations, quick factual questions) to the user's OWN Gemini API key instead of IDE plan quota. Use when the user asks to offload a commit message or quick lookup to their own API key. Requires GEMINI_API_KEY and explicit user approval; not for codebase debugging.
---

# Gemini Offload

Runs small jobs through the Gemini Developer API using the user's own key, so generation does not use the IDE plan quota. The API has its own limits and may be billed or rate-limited separately.

## Approval first
Before the first call in a session, tell the user: this sends text (a short question or a redacted staged diff) to Google's API under their key. Proceed only after they agree. Never use this for secrets, private files or large context.

## Commands (paths relative to this skill folder)
```
python scripts/gemini_offload.py check                      # key present? (no network)
python scripts/gemini_offload.py commit                     # message for STAGED changes (prints only; does not commit)
python scripts/gemini_offload.py explain-diff               # plain summary of STAGED changes
python scripts/gemini_offload.py ask "How do I undo the last commit but keep changes?"
python scripts/gemini_offload.py commit --dry-run           # show exact redacted payload, no network
```

- Key comes from env `GEMINI_API_KEY` (or `GOOGLE_API_KEY`). Never print, store or commit it. If missing, tell the user to set it (see `.env.example` in the repo root) and stop.
- Model: env `GEMINI_MODEL` or `--model`. Default is the `gemini-flash-latest` alias.
- Staged lockfiles, `.env*`, `*.pem`, `*.key`, minified and `.map` files are excluded and reported on stderr. Obvious secrets are redacted before sending with per-rule counts (values are never printed).
- After `commit`, show the message and let the user run `git commit -m` themselves unless they ask you to.

## Good fits vs bad fits
Good: commit messages, one-paragraph explanations, command lookups, docstring wording.
Bad: anything needing the codebase, multi-file reasoning, debugging, security review. Use the IDE model for those.

Note: calling the script still uses a few IDE tokens for the tool call. Users can run it directly in a terminal for zero IDE quota.
