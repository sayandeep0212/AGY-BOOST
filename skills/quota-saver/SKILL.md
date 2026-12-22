---
name: quota-saver
description: Enforces lean token and request hygiene during implementation (cheap discovery, narrow diffs, single targeted verification, concise replies). Use when the user asks to conserve tokens, stay frugal, avoid slow/expensive exploration, or keep edits minimal. Do not use solely for quota logging (`quota-guardian`) or model picking (`model-router`).
---

# Quota Saver

Goal: finish the task with the fewest tokens and requests. Follow these rules for the whole task.

## 1. Pre-flight & discover cheaply
- If `agy.py` is available in the repo, run `python agy.py task analyze "<task>"` (or `python agy.py repo scan`) once; otherwise run `python scripts/fast_context.py` once (path is relative to this skill folder) instead of many search turns.
- Use targeted symbol or grep lookups before opening files. Read only the exact line ranges needed. Never re-read a file already in context.
- Skip `node_modules`, build output, lockfiles, minified bundles and generated files.

## 2. Edit narrowly
- State the smallest change that meets the goal in at most 3 lines before editing.
- Use targeted edits or diffs. Do not rewrite whole files unless creating a new one.
- Batch related edits into one tool call.

## 3. Verify once
- Run at most one targeted test or build check after the edits.
- If the same command fails twice with the same error, stop retrying and report what you tried and what you suspect (see `debug-loop-breaker`).

## 4. Answer briefly
- Default to at most 5 bullets or a short diff. Give a longer walkthrough only if asked.
- Do not restate code or context the user already has.

## 5. Ask before expensive work
- For a task of more than about 5 steps, multi-agent work, or scanning many files, list the plan in a few lines and ask before running it.
- If the chat is long, suggest `session-handover` and a fresh chat.
- For routine or local-tool tasks, suggest a lighter tier or CLI tool (see `model-router`).
