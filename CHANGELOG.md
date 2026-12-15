# Changelog

## 0.2.0
- Added Antigravity plugin manifest (`plugin.json`) and `--target plugin` / `--target workspace-plugin` in `install.py`.
- Added `--preset` (`strict-quota`, `code-quality`, `minimal`) and read-only `--doctor` checks to `install.py`.
- Added `plugin.json` validation and `--lint` (body/description length and trigger-overlap advisories) to `validate.py`.
- Upgraded `quota-guardian` (`quota_log.py`) with `budget` daily-spend & burn-rate projections and pool-headroom switch hints in `status`.
- Upgraded `session-handover` (`handover.py`) with structured `--tried`, `--verify`, and `--constraint` sections.
- Upgraded `gemini-offload` (`gemini_offload.py`) with per-rule redaction counts (values still never printed) and staged sensitive/lockfile exclusion notices; added rule-sync unit test against `secret-guard`.
- Upgraded `context-audit` (`context_audit.py`) with `[git-ignored]` / `[unignored]` annotations in git repositories.
- Upgraded `model-router` with a No-LLM-First tier and a quota-exhausted recovery checklist.
- Tightened skill descriptions across skills to reduce trigger overlap, added negative boundary checks in `evals/EVALS.md`, added `LICENSE.md` and `CODE_OF_CONDUCT.md`, and expanded README privacy/compatibility docs.

## 0.1.0
- Initial release: quota-saver, model-router, session-handover, quota-guardian, gemini-offload, context-audit, secret-guard, debug-loop-breaker, test-first-fix, pr-reviewer.
- Installer, validator, 17 tests, CI workflow.
