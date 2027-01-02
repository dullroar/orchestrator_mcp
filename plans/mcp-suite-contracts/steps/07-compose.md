---
id: 07-compose
status: pending
depends_on: [03-discovery, 04-arguments, 05-results]
requirements: [S2, S3, S4, S5]
touches:
  - bindings.py
  - engine.py
  - runtime.py
  - server.py
  - smoke.py
  - test_engine.py
  - test_suite_discovery.py
  - test_suite_workflow.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_workflow test_engine.Validation
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Use one checked path from validation through resume

## Change

Wire 03 through 05 into the existing workflow model and compiler. Compile
v1 before validation and approval. Keep legacy jobs and their identity
calculation unchanged. Reject a changed mapping at execution. Pin inputs,
schema, policy, selected profile and verified file identities. Follow typed
producer-to-consumer edges for tokens, cursors and artifacts. Preserve the
existing job locks, single input root, deadlines and no-overwrite policy.

Keep the native result private. Project an optional v1 view only on request.
Check partial and failed items before a handoff. Update old test setup only
to supply the new optional schema and explicit proof fixtures. Preserve the
old invalid-path, stale-plan, cancellation, write-hold and receipt assertions.

## Done when

Native examples still work. A v1 workflow survives a clean restart. A
changed source, schema, mapping, approval, record, destination or digest
stops the job. An uncertain write never retries. Redacted summaries and
private results agree on status and item counts.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
