---
id: 03-discovery
status: pending
depends_on: [02-vocabulary]
requirements: [S1, S2]
touches:
  - suite_advertise.py
  - server.py
  - runtime.py
  - suite_discovery.py
  - test_suite_discovery.py
  - smoke.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_discovery
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Expose common discovery and preserve legacy probes

## Change

Implement the orchestrator's local v1 capability response and a reader for
the peers. Use the schema and vocabulary from 02. Validate the contract
version before requesting v1. Fall back to explicit legacy descriptors only
for old schemas. Keep `describe_tool`, `discover_servers`, native format
probes and the seven separate root grants. Never upgrade an unknown result
to available. A capability string cannot authorize a call.

In `smoke.py`, preserve the original eleven named operations and exercise
the new local method. Update only its surface expectations and test setup.
Include a peer that returns an advisory capability without a reviewed policy.
Preserve the other peers when one fails.

## Done when

Round-trip the common request, pagination, stale cursor, old-client calls,
limited probe results and a failed peer. Test that no response leaks roots,
private inputs or credentials. Verify an unsolicited write stays disabled.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
