---
id: 01-catalog
status: pending
depends_on: []
requirements: [S1]
touches:
  - suite_catalog.py
  - test_suite_catalog.py
  - contracts/baseline.json
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_catalog
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Capture the live names and the contracts behind them

## Change

Use `runtime.connect`, the diagnostics from the archive host and MCP's paged
tool listing. Read the orchestrator surface separately over stdio. Do not
register the orchestrator as its own peer. Record server, tool, typed paths,
required fields, defaults, effects, privacy, retries, result shape and schema
digest. Include an optional supplied client inventory. Label it unknown
when absent. Generate the sorted fixture with `python3 suite_catalog.py snapshot`
from reviewed clean revisions. Store only public contract facts. Keep absolute
paths, tool payloads and state out of the fixture.

Check the four collisions in [the baseline](../baseline.md). Compare digests
as well as names. Report a probe failure separately from an empty list. Keep
the registry read-only. Use synthetic sessions for the focused test.

## Done when

A repeated snapshot of fixed inputs has identical bytes. The report shows
the 126 peer and eleven workflow identities or an explicitly reviewed delta.
Tests detect an equal-count swap, stale client, same-version schema drift,
missing page, offline peer and a tool that lacks a policy. No write is run.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
