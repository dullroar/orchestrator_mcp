---
id: 04-arguments
status: pending
depends_on: [02-vocabulary]
requirements: [S3, S5]
touches:
  - suite_arguments.py
  - test_suite_arguments.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_arguments
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Map typed roles to the native argument sets

## Change

Build a pure compiler from the role table. Resolve each qualified operation,
then typed source, auxiliary inputs, destination and options. Support exact
file, bounded list, directory, explicit glob, pair, inline and verified
reference variants. Retain original order and duplicates where meaningful.
Use explicit seconds, pixel dimensions, profile and GPX units. Validate
against the peer schema. Test rather than guess defaults.

Reject duplicate option fields, mixed syntax, privileged roots, hidden
controls, hydration, overwrite, option paths that escape and missing roles.
Do not copy approval fields from an unrelated producer. Emit ordinary
arguments for the existing validation path. No peer calls or disk writes.

## Done when

Replay the two equivalent thumbnail calls in S3 and every reversible role
mapping. Reject a video substituted for a still list, an output directory
used as a file, an unapproved token and a raw path where inline input was
required. Native-only operations remain available through native syntax.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
