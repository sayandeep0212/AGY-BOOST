---
name: debug-loop-breaker
description: Stops expensive trial-and-error debugging. Use whenever the same error, test failure or command fails twice, the agent is guessing at fixes, or the user says it keeps failing, loops, or is burning quota while debugging.
---

# Debug Loop Breaker

On the second identical failure, STOP changing code and do this:

1. Quote the exact error (first and last relevant lines only).
2. List what you already tried, one line each, and why it did not work.
3. State 2-3 hypotheses ranked by likelihood, each with one cheap check that would confirm or reject it.
4. Run only the cheapest check, or ask the user for the missing information (versions, env, logs).
5. Make one change, then run one targeted verification.

Never repeat a fix that already failed. Never widen the search to the whole repo before the hypotheses are checked. After 2 more failed attempts, report findings and ask the user how to proceed.
