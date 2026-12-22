---
name: context-audit
description: Scans a repository for oversized, generated, minified, lock, data/log, or binary files that bloat agent context, marks whether git ignores them, and suggests ignore patterns. Use when indexing is slow, the repo is large, or the user asks what files inflate context.
---

# Context Audit

Run once per project (path relative to this skill folder):

```
python scripts/context_audit.py [PROJECT_PATH] --top 15
```

It lists the largest files with a rough token estimate (bytes / 4, heuristic only), flags binary, lock, minified and generated files, marks `[unignored]` vs `[git-ignored]` inside git repositories, and prints suggested AI-context ignore patterns. Note: lockfiles should be excluded from AI context, not blindly added to `.gitignore`. Show the user the top unignored offenders and suggested patterns, and ask before editing any ignore file. Do not read the flagged files yourself.
