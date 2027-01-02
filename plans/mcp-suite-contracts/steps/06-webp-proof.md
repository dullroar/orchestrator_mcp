---
id: 06-webp-proof
status: pending
depends_on: [02-vocabulary]
requirements: [S4, S6]
touches:
  - contracts/webp-proof.schema.json
  - webp_proof.py
  - test_webp_proof.py
lane: none
agent: codex
gate: python3 -m unittest -v test_webp_proof
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Define the independent embedded metadata verifier

## Change

Define the proof manifest and decision table in S6. Take a private inventory
of each required field and block, including identity, representation,
multiplicity, precision, exclusions and comparison mode. Match the source
hash, final file hash, policy, tool versions and independent reader evidence.
Represent absent, unavailable, unreadable and changed separately. Fail
closed on a missing category. Separate source-record, embedded-data, pixel,
color, privacy and provenance evidence.

Use synthetic proof records now. The actual encoder and independent read-back
belong to 08 and 13. The output can only hold the item or mark it eligible
for review. Never emit a delete operation or publish payload values.

## Done when

A permitted tagged still with complete matching proof passes. Every omitted
check, changed hash, stale preview, duplicate field, unsupported block or
lossy transform holds. A perfect pixel match plus a verified sidecar and
matching title alone still holds.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
