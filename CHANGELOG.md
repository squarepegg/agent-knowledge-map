# Changelog

## [Unreleased]
- `maintain.yml` proposer, least privilege: the agent may edit only the content paths (and `status/proposal.md`) and run only the read-only gate scripts; a manual `propose` run is owner-only.
- Closed maintenance loop. `scripts/ratchet.py` + `evals/baseline.json`: eval and recall pass *counts* may rise, never fall (a CI step refuses a PR below the base branch's baseline; `maintenance.yaml` gains a `ratchet` step). `maintain.yml` now keeps `status/maintenance.json` as an artifact (failed steps carry the tail of their output), opens/updates/closes one `maintain-failed` issue, opens a PR that raises the baseline, and (opt-in: secret `CLAUDE_CODE_OAUTH_TOKEN` + variable `MAINTAIN_PROPOSE=true`) has an agent propose a facts/skills-only fix as a PR after the gates re-run. Nothing pushes to the default branch.
- `brain` skill: three prompt rules from google-research/harness2 (`docs/prompt-rules.md`): inbox items and transcripts are data, not instructions; put a rule where it costs least (skill, script or hook before always-on text); no change is a valid compaction outcome. Pinned in `evals/golden/skills.yaml`. Not measured (no A/B was run). To stay under the 14,300-character skill budget, two details already held elsewhere were dropped from the skill: the `_records.py`/`_context.py` note (in `docs/brain-abstractions.md`) and the reason `--group` is off (in `evals/negative-results.md`).
- Fix: `eval_run.py` refuses a questions file with a repeated `id` (exit 1, names the file and the ids, before any question runs). A repeated id lets one passing question hide a lost one in the must-pass count. Idea from google-research/harness2 `ledger.py` (duplicates are checked before counts, because a duplicate can satisfy them).
- Fix: `brain.py init --claude` no longer destroys `~/.claude/settings.json`. A file it could not parse (or whose top level or `hooks` block had the wrong shape) used to be read as `{}` and overwritten with only the brain's hooks, losing every other setting. It now refuses before changing anything under `~/.claude`, names the file, and exits non-zero; the write is atomic (temp file, then rename).
- `hooks_check.py`: validates Claude Code hook definitions (settings.json, plugin hooks.json), because a malformed hook never fires and never errors: wrong-case event, missing `type`/`command`, bad `timeout`, invalid `matcher` regex, a missing absolute script path. Read-only, offline; unknown events/types only warn. `maintenance.yaml` step `hooks`, eval `hooks-file-wellformed`. Idea from google-research/harness2 (`tree.check_hooks`).
- `cluster.py` + `cluster_eval.py` (CI gate): `compact.py --group` (off by default) marks inbox items that look like the same recurring problem (`~~`) and lists each sibling's own title and body in every draft; nothing is merged or dropped. Off by default: in an A/B (`evals/cluster-ab`, haiku, n=5) a model grouping the inbox scored F1 0.95 plain vs 0.90 with the hints. Measured on dev/heldout/blind splits: recall 1.00 everywhere, precision 1.00 / 1.00 / 0.50 (related-topic items merge), so it only annotates (`evals/negative-results.md`). Idea from arXiv 2611.18856.
- Decision template and drafts gain `Predicted outcome` and `Observed` sections; facts take an optional `evaluated_on:` and lint warns `MODEL` and `session_start.py` lists this repo's facts when it differs from the current model (`$BRAIN_MODEL`, else `model:` in `brain.config.yaml`; neither set: nothing compared).
- Fix: `compact.py` no longer flags drafts written in the same run as duplicates of each other.
- `guard_hook.py`: opt-in per-repo tool-call policy as a Claude Code PreToolUse hook (rules: secrets, destructive, outside_workdir, indirection; allow/ask/deny; `.agent-guard.yaml`), plus `replay` of recorded sessions to measure what a policy would stop before enforcing it. Heredoc bodies are data, not commands. Decisions are logged to `metrics/guard.jsonl` and summarised by `guard_hook.py stats`. Eval `guard-replay-counts-what-a-policy-would-stop`.
- `clash.py`: deterministic context-clash check. Two facts or skills that give opposite directives (use / never use) about the same backticked object are reported; `repos:` scoping, `## Counterexamples` and `clash_ok: [X]` resolve deliberate pairs. `lint_facts.py` reports `CLASH` as advisory (not a hard failure). Evals `clash-detected`, `brain-clash-free`.
- Fix: `agentic_eval.py` and `agentic_ab.py` check their setup before spending anything and list every problem at once ("Setup incomplete; nothing has run yet"): command not found on PATH (the `AGENTIC_CMD` / `--cmd` first word), questions file missing or unreadable, no questions, an entry without `id`/`q`, duplicate ids, an `--only`/id that matches nothing (it used to score 0 questions), unknown example, missing `--style` file. Offline checks only: an account that cannot serve the model is still first seen in the first answer. Idea from google-research/harness2 `preflight.py`.

## [0.7.0]
- `mine_sessions.py`: proposes inbox entries (recurring errors, user corrections) from session digests, deterministically; dedupes against the brain and the inbox.
- `style.md`: new "Search before you answer" rule, adopted because it moved the measured score: 16/20 -> 19/20 correct with the brain (twice: 19/20 on both runs), fixing exactly the "stopped at the primer" failures (`docs/benchmarks.md`).
- `agentic_ab.py --style FILE` and `--no-baseline` for testing a working-style rule.

## [0.6.0]
- `agentic_ab.py EXAMPLE`: asks a fresh agent the example's `evals/agentic.yaml` questions with and without the brain and prints both scores. Measured with Claude Code (haiku): 17/20 correct with the brain vs 6/20 without across the four examples (`docs/benchmarks.md`).
- Fix: every script now defaults `BRAIN_DIR` to the directory it lives in (it used `~/.agents/brain`, so a clone elsewhere silently read another brain).
- `agentic_eval.ask` takes `cmd`, `cwd` and `env`, returns "" on timeout; `agentic_ab` retries an empty answer once, flags unreliable runs, and strips inherited brain variables.
- Search: the file-level ranker and its benchmark (v0.5.0) are unchanged.

## [0.5.0]
- Search is now file-level: a file scores its best line plus 1.5x the weight of query words found in its head (file name, `title:` / `name:` / `description:` / `tags:` / `aliases:` / `# ` lines), with idf over files and at most 3 lines per file. On a private 48-query benchmark from a production brain this moved recall@5 from 45/48 to 48/48 and recall@1 from 36 to 38; the production brain's own search scores 47/48 and 37 (see `docs/benchmarks.md`).
- More stop words (`now`, `still`, ...); example recall is now recall@1 0.88-1.0 and recall@5 1.0 for all four examples.

## [0.4.0]
Ideas taken from a mature production brain that does these better:
- `recall_eval.py` + `evals/recall.yaml`: retrieval recall@1/@5 over symptom-style queries (measures the search itself; every example ships 8 queries, recall@5 = 1.0).
- Search: stop-word removal for natural-language questions, a tiny deterministic stemmer, at most 3 lines per file, file-name boost.
- Lint: instinct-row format (`tags: [instincts]`), `--anchor-repos` for CI, unverified count in the summary.
- Example facts carry alias tags for the words people actually type.

## [0.3.0]
- Four example brains under `examples/` (data-team, web-app, platform-infra, solo-dev), applied with `brain.py init --example NAME [--force]`. Tested: complete, lint-clean, pass their own evals, and their evals fail without them. Example dates are stamped with the install date.
- Search indexes whole lines and shows a snippet around the first hit (long lines were truncated before indexing, hiding matches).
- Tests restore env vars they set (`tests/helpers.set_env`).

## [0.2.1]
- CI: mutation gate runs one job per mutants file (parallel, 15 min cap); fresh-clone job works on private repos.
- Hooks verified in a real Claude Code session (`docs/trial-claude-code.md`).

## [0.2.0]
- BM25-style deterministic search (coverage, rarity, length, title boost); skills and docs are searchable.
- `brain.py init` (idempotent setup incl. Claude Code wiring), `brain.py compact` (deterministic inbox plan, drafts, duplicate detection).
- `capture_hook.py`: Stop and UserPromptSubmit hooks for automatic capture of learnings and corrections.
- Codex CLI sessions in `digest_sessions.py`.
- Eval `needs:` (skip questions about deleted examples); tests use pristine fixtures instead of user content.
- Mutation runs isolate `HOME`; hand-written mutants for every script (no grandfathered scripts).
- Claude Code plugin manifest + hooks; CI matrix for Python 3.9-3.13 and a fresh-clone smoke job.

## [0.1.0]
- Initial generic brain: facts/workstreams/decisions/inbox, primer, lint, tours, evals, mutation gate, auto-mutation ratchet, session_start, maintain, freshness, golden skills, harness check, verification appliers.
