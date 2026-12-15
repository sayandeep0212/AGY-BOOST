---
name: test-first-fix
description: Fixes bugs with a failing test first, then the smallest patch. Use when the user reports a bug, regression or wrong behavior and the project has (or can easily have) tests, or asks to "fix" something that can be verified by a test.
---

# Test-First Fix

1. Reproduce: write the smallest failing test that captures the bug (reuse the project's test framework and style).
2. Run only that test and confirm it fails for the right reason.
3. Make the smallest change that fixes it. No unrelated cleanup.
4. Run that test, then the nearest related test file. Do not run the full suite unless asked.
5. Report in at most 4 lines: root cause, the change, the test added, what was run.

If no test framework exists, do not install one. Write a minimal reproduction command instead and ask before adding tooling.
