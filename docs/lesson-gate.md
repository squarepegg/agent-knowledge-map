# Lesson gate

A learning is saved only if it says when it applies, what to do, and what showed it.
Unverified hunches stay out of facts, so the brain does not accumulate confident-sounding
guesses.

## Required in a gotcha, fact or correction body

| Field | Meaning | Example |
|---|---|---|
| cue | The situation that should trigger the lesson | Editing `gates.yaml` for a Swift repo |
| lesson | The fix, command or rule | Use `xcodebuild test -only-testing`, not the whole suite |
| evidence | What was observed: failing check output, a diff, a user quote, a session reference | `done_gate` run 2026-11-12 timed out at 300s on the full suite |

"It seemed to help" and "I think" are not evidence. If any field is missing, do not write the
note. Keep it under STATE.md Open questions until it can be supported.

Never put credentials, personal data or raw transcripts in the evidence. Cite the command, diff
or session instead.

## Optional: component

Record where the lesson belongs: system prompt, guardrail, memory, tool guidance, subagent,
skill, script, or plugin/hook. During inbox compaction use it to route the fact:

| component | Destination |
|---|---|
| guardrail | A done-gate or guard check |
| skill, script | The topic skill |
| memory | A fact |
| system prompt | A one-line PRIMER entry |

## Without evidence

A fact with no evidence stays `verified: false` and `confidence: low`. It is never promoted to a
`tier: must` eval or the PRIMER. After observing the evidence, `brain.py fact verify <slug>
--source "<provenance>"` records the verification.

## Judging a rule or skill edit

To judge an edit when the task has no test oracle, run the task with and without the change and
compare the transcripts, or use a judge. Record the outcome under the eval delta rule: name the
question it moves and show before and after, or log it in `evals/negative-results.md`.

When back-testing, use only notes dated before the task. A lesson from task T must never reach
the evaluation of T itself.

## Provenance

The cue/lesson/evidence requirement follows the experience entries in google-research/harness2
(`harness2/core/library.py`), where an entry without all three is not stored. This brain applies
it as a convention in the body. Lint does not enforce it yet.
