---
name: pr-reviewer
description: Reviews a diff for bugs, security issues and risky changes without reading the whole repo. Use when the user asks for a code review, PR review, "check my changes", or wants a pre-merge sanity check.
---

# PR Reviewer

Review only the diff. If `agy.py` is available, run `python agy.py impact analyze` first to spot sensitive paths and missing tests. Get the diff with `git diff --stat` first, then `git diff` (or `git diff --staged`, or `git diff main...HEAD`) excluding lockfiles and generated files. Open surrounding code only when a hunk cannot be judged without it.

Report findings ordered by severity, max 10 items, each as: `file:line - problem - suggested fix`.
Check, in order: correctness and edge cases, security (input handling, secrets, auth), data loss or migration risk, error handling, missing tests, then style (only if it hurts readability).

End with one line: ready to merge, merge after fixes, or needs rework. If the diff is large (more than about 800 changed lines), review the riskiest files first and say what was not reviewed. Do not modify files unless asked.
