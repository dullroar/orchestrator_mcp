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
evidence: "2027-01-02 UTC at 0ea2d669523d638affc7e7c0f21d741d2f1d8889. python3 -m unittest -v test_suite_discovery exited 0. All 13 tests ran. No skips."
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

### S1 and S2 evidence

- `git status --short --branch` and `git log -5 --oneline` showed a clean
  step branch at `0557ef6`. There was no prior work to resume.
  `git show -1 -- plans/mcp-suite-contracts/steps/03-discovery.md plans/mcp-suite-contracts/plan.md`
  confirmed the portable helper requirement. `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes. `date -u +%F` gave 2027-01-02.
- `cat`, `head`, `ls`, `sed` and `rg` identified the callers, schema,
  vocabulary, legacy probes, and tests. The prior context search found
  no matching entry. Read-only `python3 -c` checks inspected the SDK,
  host and catalog. Some SDK lookups exited 1 for missing attributes.
  A schema probe also needed a named function. The corrected probes
  confirmed the SDK context, the four old signatures and all eleven
  workflow digests at protocol `2025-11-25`. A direct call outside a
  session first returned `ValueError`. It returned `ok` after the fix.
- `timeout 30s python3 -m unittest test_suite_discovery` ran nine tests
  with exit 0. `python3 -m unittest test_suite_discovery` first found
  that FFmpeg has no approved discovery route. The encoder test now
  checks the advisory result without dispatch. All eleven tests ran
  with exit 0. A new policy test found that the registry is read-only.
  The test now supplies a separate mapping. All thirteen tests ran
  with exit 0. The unchanged gate ran once in 0.406 seconds of test
  time and 1.57 seconds overall. No test skipped.
- The in-memory MCP session checked paged and filtered discovery. The
  synthetic peers checked the old signatures, failure isolation, schema
  drift, private fields and an unapproved write. No peer gained a route.
  `Host.call` already uses `tool` as a parameter. The reader sends the
  native `tool` filter on the host session after it checks the policy
  and schemas. It uses the registry deadline. Exported v1 signatures
  are proposals for the seeds. Step 12 must compare the live candidates.
- `python3 scripts/secret_guard.py --paths server.py smoke.py suite_advertise.py suite_discovery.py test_suite_discovery.py`
  and `python3 scripts/secret_guard.py --staged` found no issues or
  unscanned files. `git diff`, `git diff --check`, `git diff --cached --check`
  and `git diff --cached --stat` showed five implementation files and
  no whitespace errors.
- `git add -- server.py smoke.py suite_advertise.py suite_discovery.py test_suite_discovery.py`
  exited 128 because the sandbox mounted the linked index read-only.
  The same command outside the sandbox succeeded.
  `git commit -m "Serve paged v1 discovery and verify peer descriptors against host policy"`
  created `0ea2d66`. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --name-only 0557ef6 HEAD` confirmed the revision, clean
  tree and scope.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  `git status --short --branch` showed only this step file for evidence.
  The evidence commit uses `git add -- plans/mcp-suite-contracts/steps/03-discovery.md`
  and `git commit -m "Record discovery gate and scope evidence for step 03"`.
- The driver owns the full suite and timing under load. This focused
  check did not run the live smoke workflows. Verify both smoke modes
  on the plan head to check the installed peers and job restart.

## Resume notes

(none)
