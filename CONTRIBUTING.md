# Contributing

1. One skill = one folder in `skills/<kebab-case-name>/` with `SKILL.md` (frontmatter `name` equal to the folder name, and a "pushy" `description` that says what it does AND when to use it, max 1024 chars).
2. Keep `SKILL.md` under 150 lines (hard limit 500). Move detail to `references/` and say when to read it. Put deterministic work in `scripts/` (standard library only, Python 3.8+).
3. Scripts must: have `--help`, return meaningful exit codes, never print secrets, never modify user code, and fail with a clear message instead of a traceback.
4. Add tests in `tests/` and 2 trigger/behavior checks in `evals/EVALS.md`.
5. Run `python validate.py` and `python -m unittest discover -s tests` before opening a PR.
6. No claims about token savings without a method and numbers.
7. All contributors are expected to follow `CODE_OF_CONDUCT.md`.
