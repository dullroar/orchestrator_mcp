---
id: 03-policy
status: pending
depends_on: [02-peer]
touches:
  - plans/text-match/seeds/archive_mcp/**
  - test_text_policy_seed.py
lane: none
requirements: [R1, R4]
gate: python3 -m unittest -v test_text_policy_seed
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Prepare the archive host policy change

Create a child plan for `archive_mcp`. Cover `tool_policy.py`, trusted
commands in `verify_registry.py`, preflight and structured outcomes in
`host.py`. Include their existing tests and every affected exact-set
assertion. Derive the reviewed delta from R4 and the live suite contract.
Check both seeds together. No second registry or wildcard permission.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
