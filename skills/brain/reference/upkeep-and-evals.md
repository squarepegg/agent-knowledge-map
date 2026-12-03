# Brain: upkeep, evals and mutation testing

Moved out of SKILL.md. Read when adding or changing a script, eval question, or mutant.

## 7. Upkeep and trust
`scripts/maintain.py` (scheduled) runs primer, lint, evals, freshness and the weekly mutation ratchet from `maintenance.yaml` and records `status/maintenance.json`; check it when something seems stale. `golden_skills.py` pins what skills must keep; `harness_check.py` scores repos for agent-readiness; `apply_verdicts.py` / `apply_skill_edits.py` apply a verification pass mechanically. Details: `docs/integrations.md`.

### Keeping the brain trustworthy (evals + mutation testing)
**Evals** answer "did this edit make the brain better?"
- `scripts/eval_run.py` (free, CI): `evals/questions.yaml` maps a question to a local lookup and the substrings the answer must contain. `tier: must` fails CI; `tier: coverage` is a known gap, reported only. Add a question whenever a session had to re-learn something; promote coverage → must once answered.
- `scripts/agentic_eval.py` (costs tokens, weekly/manual): a fresh agent (`AGENTIC_CMD`, e.g. `claude -p {prompt}`) answers `evals/agentic.yaml`; graded for correctness and concision; history in `metrics/agentic.json`.
- `scripts/agentic_ab.py EXAMPLE` asks an example's `evals/agentic.yaml` questions twice, with the brain (primer, tools, brain directory) and without (no primer, no tools, empty directory), and prints both scores. The example facts are invented, so the gap is the brain's contribution.
- **Eval delta rule:** a behaviour-changing edit to the primer, skills, facts or glossary must name the question it moves and show before/after. If nothing moves, log it in `evals/negative-results.md` and drop the change.

- `scripts/recall_eval.py` measures the search itself: `evals/recall.yaml` lists symptom-style queries (what someone types when stuck, not the fact's title) with the file that should come back; it reports recall@1 and recall@5 and fails below a floor (default 0.9). A miss usually means the fact lacks the words people use: add them as alias `tags:`. Queries written by someone who just read the titles are optimistic; add queries from real sessions over time.
- Instinct rows (`facts/user-instincts.md`, `tags: [instincts]`) have the shape `- **When** trigger -> **do** action. _Evidence:_ date, what was said. high|medium|low.` and are linted.

**Mutation testing** answers "would the tests notice if this script broke?"
- Hand-written mutants: `tests/mutants/<script>.yaml` lists exact `old → new` swaps (dropped guard, flipped threshold, off-by-one). `python3 scripts/mutation_check.py tests/mutants/<script>.yaml` must report all killed, no survivors, no stale. Fix survivors by adding tests, never by deleting mutants.
- Legacy scripts: `scripts/auto_mutate.py <script>` auto-mutates and lists surviving lines; `--update` records scores in `tests/mutants/legacy_scores.json`; `--check` (weekly CI) fails on any drop. Scripts without hand-written mutants live in `tests/mutants/GRANDFATHERED.txt`, which may only shrink.

**Definition of done for a new script/generator/checker** (enforced by `tests/test_definition_of_done.py`): tests written from the spec and known gotchas first; a `tests/mutants/<script>.yaml` with all mutants killed; read-only/offline unless its job is otherwise; no secrets in output; `_guard.write_json_guarded` on catalog writes (refuses >30% shrink); an eval question proving the answer is findable; and automatic upkeep (CI or scheduled job) so no manual step keeps it current.
