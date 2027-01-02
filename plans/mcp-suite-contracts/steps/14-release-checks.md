---
id: 14-release-checks
status: pending
depends_on: [13-webp-roundtrip]
requirements: [S1, S2, S3, S4, S5, S6]
touches:
  - README.md
  - docs/README.md
  - docs/suite-contracts.md
  - test_suite_examples.py
  - suite_live.py
  - plans/mcp-suite-contracts/records/acceptance.md
lane: peer-wave
agent: codex
gate: python3 suite_live.py acceptance --wave peers
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Prove compatibility and document the rollout

## Change

Write the native-to-v1 migration table and runnable examples for all eight
servers. Test examples through their public parsers. Use the fixed tasks
in [acceptance](../spec.md#acceptance) with native discovery and with v1.
Record correct first selections, initial argument validity, extra calls,
clarification and unsafe choices. Include a stale direct client and an old
host with newer peers. Show how to restore the prior working revisions.

The acceptance command must include verified child identities, the live
checks from 12, the independent WebP proof from 13 and the example tests.
Record public revisions, changed keys, results, skips, unresolved exceptions
and rollback order. Do not check in runtime paths or private results.
Before release, the operator must compare each merged tree with its reviewed
candidate and run the same matrix on the published revisions. A new pin
requires fresh CI. Keep old syntax until a separate reviewed retirement.

## Done when

Each S1–S6 row has positive and negative evidence. All baseline routes and
legacy calls still work. Every proposed addition has a tested policy.
The examples make no automatic deletion decision. The parent remains
subject to the full and hosted gates in the plan.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
