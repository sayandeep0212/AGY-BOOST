---
name: model-router
description: Advises whether a task needs an LLM at all (local tool first) or which model tier fits (light vs medium vs heavy), plus recovery steps when a pool is empty. Use when choosing a model, asking "which is cheaper", or when a pool hits 0%. Advice only; cannot switch models or read quota.
---

# Model Router

This skill gives advice. It cannot switch models or read quota. The user switches in the model picker.

1. Check **No-LLM-First**: if a deterministic local tool solves it cleanly (formatter, linter, typechecker, `rg`, `git`, or a local script), recommend that before spending any model turn.
2. Otherwise classify the task as **light**, **medium**, or **heavy** using `references/model-matrix.md` (read it only if unsure).
3. Reply in 1-2 lines: recommended approach/tier, why, and what to do if that pool is empty.
4. Quotas are tracked per pool and per window (5-hour and weekly) and vary by plan. Ask the user to check the Models / Usage screen (or `/usage` in the CLI) rather than assuming a pool is empty.
5. If a pool is empty, follow the recovery checklist in `references/model-matrix.md`: save handover if mid-task, finish local-only work, check another pool that still has headroom, or use `gemini-offload` for small jobs with the user's own API key.
6. Never switch provider, spend credits, or call an external API without explicit user approval.
