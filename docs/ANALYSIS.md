# Design analysis

Four answers (A-D, in the order they were collected) were compared before building v0.1. Their claims were checked against each other and against official/forum material; unverified specifics were not used.

## Where they agree (built)
- Skills cut **token use**; they cannot beat server-side quota or unlock models. (A, B, C, D)
- Use progressive disclosure: short `SKILL.md`, details in `references/`, work in `scripts/`. (A, D)
- Skills: quota saver, model advisor, context/handover, quota tracking. (all)
- Do not bundle everything in one skill; keep descriptions sharp. (A, D)

## Conflicts and decisions (v0.1)
| Topic | What was said | Decision |
|---|---|---|
| Install paths | `.agents/skills` vs `.agent/skills`; global `~/.gemini/config/skills`, `~/.gemini/antigravity/skills`, `~/.antigravity/skills` | Installer supports each as a named target + `--doctor`; default `.agents/skills` |
| Reading quota | A and C: usage endpoint / CLI scripts; B: no supported interface, avoid scraping; D: `/usage` in CLI | Manual readings only (`quota-guardian`); no scraping |
| Switching models | C: script switches models; B, D: advice only | Advice only (`model-router`); never silent switching |
| Account rotation | C: rotate accounts when one hits the limit | Excluded: likely against terms and unfair to the provider |
| Numbers | A: "40-60% savings"; C: "~1.1M weekly tokens", "5-minute cache TTL" | Not used. No unverified numbers appear in the repo |
| Quota pools | B: Gemini shared, Claude separate; forum reports vary | Skills tell users to check their own usage screen rather than hardcode pools |
| `disable-model-invocation` | D (a Claude Code frontmatter field) | Not used, for cross-tool portability |
| Plugin packaging | A, D | Shipped in v0.2 once `plugin.json` schema was verified |
| Local models (Ollama) | A, B | Roadmap v0.2 candidate (only if requested) |
| MCP server / dashboard | B | Roadmap v0.3; adds complexity and failure modes |
| Own API key for small jobs | User idea; B notes BYO key support in newer desktop versions | Built as `gemini-offload` with approval, redaction, dry-run |

## External review triage (v0.2)
Three independent reviews of v0.1 were evaluated against AGY BOOST's principles (honest, small, local-first, safe, verified, portable).

### Adopted
- **Verified `plugin.json` manifest + `--target plugin` / `workspace-plugin`:** Antigravity's `plugin.json` schema (`name`, `displayName`, `description`, `version`, `suggestedPrompts` up to 3) is confirmed; validated by `validate.py`.
- **`install.py --doctor` & `--preset`:** Read-only environment/folder check (solves path confusion without modifying disk) plus curated subsets (`strict-quota`, `code-quality`, `minimal`).
- **Burn-rate, daily budget planner & pool-headroom hints (`quota_log.py budget` / `status`):** Computes safe daily spend and projected depletion from user-entered readings without hardcoding vendor pools.
- **Structured `HANDOFF.md` (`handover.py`):** Added optional `--tried`, `--verify`, and `--constraint` sections so fresh chats avoid repeating failed attempts.
- **Per-rule redaction summary & staged sensitive-file guard (`gemini_offload.py`):** Reports matched rule categories (never values), flags staged `.env*`/`*.pem`/`*.key` exclusions, and enforces rule-list parity with `scan_secrets.py` in unit tests.
- **Git-ignore awareness (`context_audit.py`):** Marks `[unignored]` vs `[git-ignored]` inside git repos so users focus on bloat that is not already ignored.
- **No-LLM-First tier & quota-exhausted recovery checklist (`model-router`):** Nudges deterministic local CLI tools before spending any model turn, and gives an ordered continuation checklist at 0% quota.
- **Description hygiene & `validate.py --lint`:** Tightened descriptions to reduce trigger overlap and added automated overlap/length linting plus negative eval checks in `evals/EVALS.md`.

### Rejected or deferred on purpose
- **Adding 4-6 new overlapping skills (`task-intelligence`, `task-planner`, `loop-detector`, `quota-planner`, `verify-before-done`):** Duplicates existing skills (`model-router`, `quota-saver`, `debug-loop-breaker`, `quota-guardian`, `test-first-fix`) and increases trigger collisions. Upgraded existing skills instead.
- **AI Waste Detector / Quota-burn leaderboard:** Scripts cannot inspect private IDE conversation turns or provider telemetry without scraping app internals. Deferred unless a documented local export format exists.
- **Shared cross-skill JSON state file:** Adds fragile hidden state and breaks skill independence.
- **Hardcoded plan profiles (e.g., Jio/Pro/Ultra or model codenames) and `/usage` output scraping:** Plans, model names, and CLI `/usage` formatting change and are not guaranteed stable.

## Mindset
1. **Honest:** say what a skill cannot do.
2. **Small:** few skills, short bodies, on-demand loading.
3. **Local-first:** scripts do the work for zero tokens.
4. **Safe:** no secrets printed, no silent spending, no destructive commands.
5. **Verified:** every script has tests; CI runs them.

## Roadmap
- Future candidates (only when requested): `local-offload` (Ollama on localhost), `repo-map`, MCP server wrapping the scripts, local read-only usage viewer for `quota.jsonl`.
