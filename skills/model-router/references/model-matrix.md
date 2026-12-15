# Task -> tier matrix

Model names change often. Treat names as examples and trust the model picker in your app.

| Tier | Typical tasks | Example choices |
|---|---|---|
| None (Local tool first) | formatting, linting, import sorting, simple search/count, diff stats, lockfile/secret checks | local CLI (`prettier`, `ruff`, `eslint`, `rg`, `git`, or project scripts) — zero model tokens |
| Light | rename, boilerplate, docstrings, commit message, small bug with a clear error, "what does this do" | lightest/fastest model available (e.g. a Flash-class model) |
| Medium | feature in 1-3 files, writing tests, moderate refactor, code review of a small diff | mid-tier model |
| Heavy | architecture, multi-file refactor, hard or intermittent bugs, security review, performance work | strongest model you have quota for |

## Rules of thumb
- Ask "does this need an LLM?" before picking a model.
- Start one tier lower than your instinct; escalate only after one failed attempt.
- Do not use high "thinking/reasoning" settings for light tasks.
- Quota pools are separate per vendor family on some plans. If one pool is empty, another may still work.

## When quota is exhausted (recovery checklist)
1. If mid-task, save state with `session-handover` (`HANDOFF.md`) before context is lost.
2. Knock out any remaining local-only work (tests, linting, formatting, git hygiene).
3. Check the Usage screen (or `quota-guardian` status) for another pool that still has quota.
4. For small self-contained items (commit messages, short explanations), offer `gemini-offload` (requires user's own API key and approval).
5. Otherwise wait for the next 5-hour or weekly reset and resume from `HANDOFF.md`.

## Personal overrides
Put your own preferences below (the agent will honor them):

```
# my overrides
# light  -> <model name>
# heavy  -> <model name>
```
