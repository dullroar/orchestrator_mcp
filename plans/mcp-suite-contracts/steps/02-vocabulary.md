---
id: 02-vocabulary
status: pending
depends_on: [01-catalog]
requirements: [S1, S2, S3, S4]
touches:
  - contracts/v1.schema.json
  - contracts/roles.json
  - suite_contract.py
  - test_suite_contract.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_contract
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Define one vocabulary without losing native meaning

## Change

Use the installed JSON Schema validator. Define request, operation, result
and proof schemas from [S1 through S4](../spec.md). Freeze required fields,
version negotiation, limits and optional extensions. Map every catalog key to
one action, subject, typed roles, option units and output meaning. Specify an
explicit native-only reason when a reversible mapping is unsafe. Retain the
native schema digest. Use the public name at the boundary and one alias table.

Test the native spelling, effect and cardinality for each collision. Cover
cases where a singular field accepts a glob and a plural field resolves
to one input. Do not invent a global input-to-path substitution or a second
policy registry. Keep the definitions local and dependency-free for peers.

## Done when

Validate one positive and one negative example per role and all catalog
entries. Reject duplicate keys and unclassified operations. Ambiguous tasks
need a subject or a question. No bare method chooses a server.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
