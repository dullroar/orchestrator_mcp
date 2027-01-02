---
id: 07-fleet
status: pending
depends_on: [06-discovery]
touches:
  - README.md
  - .github/workflows/workflows.yml
  - smoke.py
  - test_engine.py
  - test_passage_workflows.py
lane: none
requirements: [R1, R2, R3, R4]
gate: python3 -m unittest -v test_passage_workflows && python3 smoke.py --fleet
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Exercise direct calls, templates and recovery on the full suite

Use isolated roots, trusted peer interpreters and the step 04 revisions.
Run [the recipes](../workflows.md) over real stdio. Test all workflow
operations, cancellation, resume with a stale bundle, private results,
offline peers and denial cases. Compare native and hosted spans, counts
and flags. Verify the current host and coordinator tool sets separately.

Advance the hosted archive dependency pin to the verified policy commit.
Preserve the two OS jobs and all existing assertions. Keep the private
fleet trial separate from tests that require only the pinned archive.
Document setup, bounded examples, errors and rollback. Record both OS
jobs, full scope, input revisions and skipped cases. Use these results
for the mail integration trial. Do not enable a route on partial evidence.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
