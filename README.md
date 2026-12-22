# AGY BOOST

**Ten small, tested agent skills that help you get more done per unit of quota.**
Works with Google Antigravity (as standalone skills or an installable plugin via `plugin.json`) and any tool that reads the open Agent Skills layout (`SKILL.md` folders): Gemini CLI, Claude Code, Cursor and others.

> Fewer skills, not more. Every skill is short, loads only when needed, ships with scripts that run locally for zero model tokens, and is covered by tests.

## What skills can and cannot do

| Can | Cannot |
|---|---|
| Cut tokens per task (No-LLM-first checks, less re-reading, smaller edits, shorter answers) | Raise, reset or bypass server-side 5-hour or weekly quota |
| Run local scripts instead of spending model turns | Unlock models your plan does not include |
| Move small jobs to **your own** Gemini API key (`gemini-offload`) | Read your private quota numbers (you enter them) |
| Save and restore structured context so you can start a fresh, cheap chat | Switch models for you (advice only) |

## Skills

| Skill | What it does | Has script |
|---|---|---|
| `quota-saver` | Lean-usage rules: pre-flight snapshot, narrow edits, one verification, short answers | yes |
| `model-router` | Advice on No-LLM-first vs light/medium/heavy tier + quota-exhausted recovery checklist | no |
| `session-handover` | Writes/reads structured `HANDOFF.md` (including tried-and-failed, acceptance check, constraints) | yes |
| `quota-guardian` | Local quota log, status & pool-headroom hints, daily budget planner, burn-rate projections | yes |
| `gemini-offload` | Commit messages, diff explanations and quick questions via your own Gemini API key | yes |
| `context-audit` | Finds files that bloat context, marks git-ignored vs unignored, suggests ignore patterns | yes |
| `secret-guard` | Scans staged changes or files for leaked secrets (values never printed) | yes |
| `debug-loop-breaker` | Stops repeated failed fixes and forces hypotheses first | no |
| `test-first-fix` | Failing test first, then the smallest patch | no |
| `pr-reviewer` | Diff-only review ordered by severity | no |

## Install

Requires Python 3.8+ (standard library only) and git.

```bash
git clone https://github.com/sayandeep0212/agy-boost.git
cd agy-boost
python install.py --doctor                          # read-only check of detected folders
python install.py --list                            # list all skills and presets
python install.py                                   # all skills -> ./.agents/skills (current project)
python install.py --preset strict-quota             # install a curated subset
python install.py --target plugin                   # -> ~/.gemini/config/plugins/agy-boost
python install.py --target global                   # -> ~/.gemini/antigravity/skills
python install.py --skills quota-saver session-handover --dry-run
```

**Targets:** `workspace` (`.agents/skills`), `workspace-legacy` (`.agent/skills`), `global` (`~/.gemini/antigravity/skills`), `global-config` (`~/.gemini/config/skills`), `claude` (`~/.claude/skills`), `plugin` (`~/.gemini/config/plugins/agy-boost`), `workspace-plugin` (`.agents/plugins/agy-boost`), `custom` (`--dest`).

**Presets:**
- `strict-quota`: `quota-saver`, `session-handover`, `quota-guardian`, `context-audit`, `model-router`
- `code-quality`: `test-first-fix`, `debug-loop-breaker`, `pr-reviewer`, `secret-guard`
- `minimal`: `quota-saver`, `session-handover`, `model-router`

Antigravity versions have used different folder names. Run `python install.py --doctor` or check `/agy-customizations` to confirm which path your version reads.

## Use

In your agent chat, type `/` and pick a skill, or just describe the task; skills trigger from their descriptions. Examples:

- "Fix the login bug, keep quota low" -> `quota-saver`, `test-first-fix`
- "Generate a commit message using my own Gemini API key" -> `gemini-offload`
- "Context is huge, continue in a new chat" -> `session-handover`
- "How much quota can I spend per day for the next 3 days?" -> `quota-guardian`

### Gemini API key offload (optional)

```bash
export GEMINI_API_KEY="..."          # PowerShell: $env:GEMINI_API_KEY="..."
python skills/gemini-offload/scripts/gemini_offload.py check
git add -p
python skills/gemini-offload/scripts/gemini_offload.py commit --dry-run   # see exact redacted payload
python skills/gemini-offload/scripts/gemini_offload.py commit
```

Run it yourself in a terminal for zero IDE quota. If the agent runs it, the tool call itself still costs a few IDE tokens. The API key has its own limits and billing rules, and data sent to Google's API is governed by Google's terms for your account type. Staged lockfiles and sensitive files (`.env*`, `*.pem`, `*.key`) are excluded automatically, and obvious secrets are redacted with per-rule counts before sending — always review `--dry-run` output for sensitive repos. Never commit your key (`.env` is git-ignored).

## Privacy & local data

- **Stored locally:** Only `quota-guardian` writes persistent history, to `~/.agy-boost/quota.jsonl` (override with `AGY_BOOST_HOME`). Delete that file or folder at any time to clear your history. `session-handover` writes `HANDOFF.md` only when you run `write`.
- **Sent externally:** Nothing, unless you explicitly run `gemini_offload.py` without `--dry-run`, which sends only the prompt or redacted staged diff to Google's Gemini API under your own key.
- **Never printed or stored:** API keys and matched secret values.

## Tool compatibility

| Tool | Format support | Status |
|---|---|---|
| Google Antigravity | `skills/<name>/SKILL.md` + `plugin.json` manifest | Manifest format & layout validated locally |
| Gemini CLI / Claude Code / Cursor | Open Agent Skills `SKILL.md` layout | Portable frontmatter (`name`, `description` only); end-to-end live testing varies by client version |

## Develop and test

```bash
python agy.py repo scan                  # local-first repository profile (--json supported)
python agy.py task analyze "Fix auth"    # rank relevant files, tests & rough context estimate
python agy.py impact analyze             # check working-tree changes for risk & missing tests
python validate.py --lint                # layout, frontmatter, plugin.json, references, overlap lint
python -m unittest discover -s tests -v  # script tests (a local mock stands in for the Gemini API)
```

See `CONTRIBUTING.md`, `CODE_OF_CONDUCT.md`, `SECURITY.md`, `docs/ANALYSIS.md` (design decisions) and `evals/EVALS.md` (trigger and behavior checks).

## Not included on purpose

- **Multi-account rotation.** Switching accounts to dodge limits can breach service terms.
- **Scraping app internals for quota or turn telemetry.** Fragile and possibly disallowed; `quota-guardian` uses readings you enter.
- **Hardcoded plan profiles or model-name tables.** Plans and model names change frequently; `model-router` stays generic and tells you to check your usage screen.

## License
MIT (see `LICENSE` / `LICENSE.md`). Not affiliated with Google or Anthropic.
