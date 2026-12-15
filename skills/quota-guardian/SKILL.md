---
name: quota-guardian
description: Logs user-entered 5-hour and weekly quota percentages locally, warns on low pools, calculates safe daily budgets until reset, and flags other pools with headroom. Use when recording quota readings, checking burn rate, or planning weekly spend. Cannot read private account quota itself.
---

# Quota Guardian

Be honest about data: this skill cannot read quota from the app. It stores readings the user types in (from the Models/Usage screen or the CLI `/usage` command) and computes trends locally. Never invent or estimate a quota number.

## Record a reading
Ask the user for the current percentages, then run (paths relative to this skill folder):

```
python scripts/quota_log.py add --pool gemini --five-hour 80 --weekly 55
python scripts/quota_log.py add --pool claude --five-hour 100 --weekly 90 --note "after refactor"
```

Pools are free-form names (`gemini`, `claude`, ...). Percentages are what remains (0-100).

## Check status before a big task
`python scripts/quota_log.py status` prints the latest reading per pool, its age, warnings when weekly is under 20% or 5-hour is under 15%, and whether another logged pool still has headroom.

## Plan a weekly budget and burn projection
```
python scripts/quota_log.py budget --pool gemini --days-left 3.5
```
Prints a safe daily spend (`%/day`) from the latest reading (or `--weekly PCT`), plus observed burn pace and projected % at reset when at least two timed readings exist in the current cycle.

## Weekly report
`python scripts/quota_log.py report --days 7` shows average/largest drop per reading, observed burn pace when measurable, and readings treated as resets.

Data lives in `~/.agy-boost/quota.jsonl` (override with `AGY_BOOST_HOME`). Nothing leaves the machine.
