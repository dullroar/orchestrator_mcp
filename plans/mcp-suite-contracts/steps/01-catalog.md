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
evidence: "2027-01-01. c42dd649d758a8a6c9d07c54a43fd085f9e35aaa. python3 -m unittest -v test_suite_catalog ran 11 tests in 0.140 s. Exit 0. No skips."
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

### S1 evidence

- `git status --short --branch` and `git log -5 --oneline` showed a clean
  step branch at `cb32b37`. The seven clean peer heads matched the reviewed
  changes. [The fixture](../../../contracts/baseline.json) records the eight
  source revisions and all qualified names. Only the new catalog files were
  untracked during capture.
- `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` found no errors
  or notes.
- The first Python discovery probe stalled in the sandbox. I stopped it.
  A minimal AnyIO worker probe with `timeout 8s` exited 124. The bounded
  discovery probe outside the sandbox listed all seven peers. The live
  commands below ran there. They used initialization and `tools/list` only.
- `python3 suite_catalog.py snapshot` exited 0 on the initial capture and
  both captures with the final result shape. `sha256sum contracts/baseline.json`
  gave the same digest for the last two captures,
  `0539150d4abd28bc51697054e5a87d53226f983d1d983df78596145eb1be1129`.
- `python3 -m unittest test_suite_catalog` ran 10 tests and then 11 after
  the client digest case. Both runs exited 0. The gate above ran once.
  The fixture tests checked all four collisions. Synthetic sessions covered
  drift, failed probes, missing pages and absent policies. No tests skipped.
- `python3 scripts/secret_guard.py --paths suite_catalog.py test_suite_catalog.py contracts/baseline.json`
  and `python3 scripts/secret_guard.py --staged` found no issues or unscanned files.
  `git diff --check` and `git diff --cached --check` reported no errors.
  The sandbox denied the first `git add` on the worktree index. The local
  stage and commit succeeded outside the sandbox.
- `python3 suite_catalog.py check` exited 0 at the recorded implementation
  commit. All 126 peer names were registered and enabled. All 11 workflow
  tools matched. The client view was unknown because no inventory was supplied.
  The driver owns the broader checks and status.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported all five checks OK.

## Resume notes

(none)
