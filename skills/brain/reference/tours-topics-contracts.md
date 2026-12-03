# Brain: tours, topic skills, extension contracts, domain language

Moved out of SKILL.md. Read when the task is a long high-stakes workstream (tours), a topic outgrowing facts, an extension contract, or shared domain language.

## 4. Tours (optional, for long high-stakes workstreams)
`workstreams/<slug>/TOUR.md` is a curated path Need → Decision → Design → Code → Test → Risk → Question; each waypoint has a one-line *why* and a content-hashed anchor. `STATE.md` = status, `TOUR.md` = why. The human authors, the agent audits: `scripts/tour_lint.py <TOUR.md>` (check), `--pin` (owner, after re-reading), `--review` (prints diffs for stale waypoints; edits nothing), `--backtest`. Prefer `#h:<heading>` anchors. Never silently fix a stale waypoint.

## 5. Topic skills
When a topic accumulates >~8 facts or is needed repeatedly, create `skills/<topic>/SKILL.md` (frontmatter `name` = dir, trigger-rich `description` ≤1024 chars; terse imperative body). Move detail out of facts, set `skill:` on related glossary/capability entries, rebuild the primer. Symlink `skills/*` into your agent's skills dir.

### Project extension contracts
When a recurring task requires rediscovering design choices, capture its supported extension point as a fact using `templates/extension-contract.md` (`kind: extension-contract`). Record **need, use, guarantees, boundary, enforcement, example, choices_removed, change_when**. Reference one canonical implementation and an executable project check; validate the actual boundary before marking the fact verified. Keep details out of the primer.

Use and preserve the supported abstraction while its guarantees fit the task. When requirements differ, inspect the implementation, extend or replace the abstraction and its checks, then update the contract. When proposing one, name the choices it removes and how violations are detected. Brain lint checks contract structure; project lint/tests enforce code boundaries. See `docs/brain-abstractions.md`.

### Shared domain language
Before extending a project, search its glossary and use its canonical terms in the relevant bounded context. A shared name conveys a model; inspect code/tests when claiming the implementation follows it. Here domain-driven design is distinct from the doubt-driven-development review workflow.

For a recurring ambiguity, add an opt-in `record_version: 1` glossary entry (`term`, `context`, `kind`, `one_liner`, optional `aliases`, `definition: facts/<topic>.md`) and a linked fact from `templates/domain-language.md`. Keep details out of the primer. Qualify the context when meanings differ; do not impose one vocabulary across unrelated domains. Strict lint checks ambiguity and links, not meaning. See `docs/domain-language.md` and the two `Verified` examples in glossary.yaml.

