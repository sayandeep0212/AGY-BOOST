---
name: session-handover
description: Writes and reads a structured HANDOFF.md (goal, done, tried-and-failed, next steps, acceptance check, constraints, git state) so a long chat can be replaced by a fresh one. Use when starting a new chat, pausing work, context feels bloated, or resuming from HANDOFF.md.
---

# Session Handover

Long chats re-send their whole history every turn. A short handover file plus a fresh chat is far cheaper.

## Save (end of session or when the chat gets long)
Run, filling the quoted values yourself from the conversation (keep each item to one short line):

```
python scripts/handover.py write \
  --goal "<one-line goal>" \
  --done "<confirmed completed item>" \
  --tried "<dead end already tried and why it failed>" \
  --next "<exact next step>" \
  --verify "<acceptance check or test command>" \
  --file "<key/file.py>" \
  --constraint "<do-not-touch file or active constraint>" \
  --note "<decision or gotcha>"
```

It writes `HANDOFF.md` in the project root and adds branch and changed files automatically. All list flags (`--done`, `--tried`, `--next`, `--verify`, `--file`, `--constraint`, `--note`) are repeatable and optional. Tell the user to start a new chat and say: "Read HANDOFF.md and continue."

## Restore (start of a new chat)
Run `python scripts/handover.py read` and continue from "Next steps". Do not re-investigate items under "Done" and do not repeat approaches under "Tried and failed".

## Rules
- Never put secrets, tokens or credentials in the handover file.
- Suggest adding `HANDOFF.md` to `.gitignore`.
- Paths in commands are relative to this skill folder.
