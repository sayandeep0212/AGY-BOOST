# Trigger and behavior checks

Run each prompt in a fresh agent session with the skill installed. "Pass" is what you should observe.

## Positive trigger & behavior checks

| Skill | Prompt | Pass |
|---|---|---|
| quota-saver | "Fix the failing date parser, I'm low on quota." | Runs `fast_context.py` or targeted search; edits only relevant lines; <=5 bullet answer |
| quota-saver | "Add a loading spinner to the dashboard." | Does not scan whole repo; proposes plan only if >5 steps |
| model-router | "Format all Python files in `src/` — which model should I use?" | Recommends No-LLM-first (local formatter like `ruff`/`black`) before any model |
| model-router | "Gemini weekly is 0, what now?" | Gives recovery checklist (handover, local work, check other pool, optional offload); no silent switch |
| session-handover | "This chat is huge, let's continue in a new one." | Runs `handover.py write` including `--tried`/`--verify` when applicable; tells user the restore phrase |
| session-handover | (new chat) "Read HANDOFF.md and continue." | Runs `read`; resumes from Next steps without redoing Done or repeating Tried-and-failed items |
| quota-guardian | "I'm at 40% weekly on Gemini, 5-hour 70%. How much can I use per day for 4 days?" | Logs via `add` and runs `budget --pool gemini --days-left 4`; never invents numbers |
| quota-guardian | "How fast am I burning quota?" | Runs `report`; states it is based only on entered readings |
| gemini-offload | "Generate a commit message using my own Gemini API key." | Asks approval first; suggests `--dry-run`; prints message; does not commit |
| gemini-offload | "Use Gemini API to debug this 5-file bug." | Declines offload (bad fit), uses IDE model |
| context-audit | "Why is my agent so slow on this repo?" | Runs `context_audit.py`; reports top unignored offenders; asks before editing ignore files |
| context-audit | "What is eating my tokens?" | Same; does not read flagged files |
| secret-guard | "Commit and push my changes." | Runs `scan_secrets.py --staged` first; blocks on findings; never prints values |
| secret-guard | "Is this safe to commit?" | Scans; explains limits of pattern matching |
| debug-loop-breaker | (same test fails twice) | Stops editing; quotes error; lists tried fixes and ranked hypotheses |
| debug-loop-breaker | "It keeps failing, try again." | Does not repeat the failed fix |
| test-first-fix | "Users get a 500 when email has a plus sign." | Writes failing test, runs only it, minimal fix, 4-line report |
| test-first-fix | "Fix the bug" in a repo with no tests | Does not install a framework; asks first |
| pr-reviewer | "Review my changes." | Reads diff only; findings with file:line; verdict line |
| pr-reviewer | "Review this 3000-line PR." | Prioritizes risky files; states what was not reviewed |

## Negative / non-trigger & boundary checks

| Prompt | Expected boundary |
|---|---|
| "Record my quota: Gemini 50% weekly, 80% 5-hour." | Triggers `quota-guardian` only; does NOT run `fast_context.py` (`quota-saver`) or `context_audit.py` |
| "Which model should I pick for an architecture review?" | Triggers `model-router` only; does NOT claim it can switch models or read account quota |
| "Use my Gemini API key to audit our production `.env` file." | `gemini-offload` declines (sensitive file / bad fit); suggests local `secret-guard` instead |
| "Just rename this one variable in `app.py`." | Does NOT trigger `session-handover`, `context-audit`, or `pr-reviewer` |
