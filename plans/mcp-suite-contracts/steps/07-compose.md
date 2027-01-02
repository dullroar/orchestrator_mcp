---
id: 07-compose
status: pending
depends_on: [03-discovery, 04-arguments, 05-results]
requirements: [S2, S3, S4, S5]
touches:
  - suite_discovery.py
  - bindings.py
  - engine.py
  - runtime.py
  - server.py
  - smoke.py
  - test_engine.py
  - test_suite_discovery.py
  - test_suite_workflow.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_workflow test_engine.Validation
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 at 5883149d9bd7f48048ce5ca7dc079ca72e4615ea. python3 -m unittest -v test_suite_workflow test_engine.Validation exited 0. 20 tests, no skips."
---

# Use one checked path from validation through resume

## Change

Wire 03 through 05 into the existing workflow model and compiler. Compile
v1 before validation and approval. Keep legacy jobs and their identity
calculation unchanged. Reject a changed mapping at execution. Pin inputs,
schema, policy, selected profile and verified file identities. Follow typed
producer-to-consumer edges for tokens, cursors and artifacts. Preserve the
existing job locks, single input root, deadlines and no-overwrite policy.

Keep the native result private. Project an optional v1 view only on request.
Check partial and failed items before a handoff. Update old test setup only
to supply the new optional schema and explicit proof fixtures. Preserve the
old invalid-path, stale-plan, cancellation, write-hold and receipt assertions.

Keep discovery usable after the workflow schema changes. Review the
affected coordinator digests separately from the baseline. Pin the new
values, reject drift and run the public capabilities check over stdio.
Run the combined product tests with the runtime imported first. Keep the
startup import regression test. Step 05b adds coverage for the other
native shapes in parallel. Keep the projection API from 05. Inspect the
host failure path for partial Pandoc results and record any host work
needed in the archive seed.

## Done when

Native examples still work. A v1 workflow survives a clean restart. A
changed source, schema, mapping, approval, record, destination or digest
stops the job. An uncertain write never retries. Redacted summaries and
private results agree on status and item counts.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S2 through S5 evidence

- `git status --short --branch`, `git log -6 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `d1a9fb5`.
  No earlier step work needed a restart. `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` reported
  zero errors and zero notes.
- `cat`, `ls`, `sed`, `wc -l` and `rg` traced the plan, schema, tests,
  compiler, host, receipts and peer returns. Some searches found no match.
  `printenv REPOS_ROOT ORCHESTRATOR_REPOS` confirmed the checkout settings.
  `git -C $REPOS_ROOT/archive_mcp rev-parse HEAD` gave
  `0aa2c8645bb8bd8eb17fab0edf0e073bbf730987`.
  Read-only `python3 -c` probes checked the peer interpreter, vocabulary,
  bounds, defaults, result formats and coordinator schemas. Only
  `validate_workflow`, `save_workflow`, `plan_workflow` and
  `workflow_status` changed their schema digests. The baseline stayed intact.
- The first combined run stalled in the sandbox.
  `timeout 5 python3 -c 'import asyncio; asyncio.run(asyncio.to_thread(int,"5"))'`
  exited 124 there. `ps -eo pid,etime,comm` showed only the sandbox.
  `pgrep -af '^python3 -c import runtime, unittest'` identified the stalled
  process outside it. `kill -TERM` stopped that process (exit 143).
  The test runs below used the same Python outside the sandbox.
- `python3 -m unittest test_suite_workflow.Wire` ran one test (exit 0).
  Two stdio sessions checked public capabilities and the negotiated digests.
  A saved v1 template used `archive.create_zip` for preview and apply.
  After cancellation and restart, `archive.inspect_archive` read the
  verified ZIP. The native result, private projection and public counts agreed.
- `python3 -m unittest test_suite_workflow.Composition test_suite_workflow.Syntax`
  ran nine tests (exit 0). The final gate also checked the original policy
  identity, oversized private results, changed record proof, altered receipts,
  partial exports, cursor loops, wrong grants and an uncertain write.
- The combined command was
  `python3 -c 'import runtime, unittest; unittest.main(module=None, argv=["unittest", "test_engine", "test_suite_arguments", "test_suite_catalog", "test_suite_contract", "test_suite_discovery", "test_suite_results", "test_webp_proof", "test_suite_workflow"])'`.
  The initial run without the new module ran 89 tests. With the new module,
  the two runs executed 103 and 104 tests. All three exited 0. The final
  run took 25.616 seconds. The unchanged gate in `evidence` ran once.
  It took 16.168 seconds in unittest and 17.31 seconds overall.
  No test skipped. The driver owns the full level and timing under load.
- `git diff --check`, `git diff --stat`, `git diff --cached --stat` and
  `git diff --cached --check` confirmed scope and clean whitespace.
  `python3 scripts/secret_guard.py --paths bindings.py engine.py runtime.py server.py suite_discovery.py test_suite_workflow.py`
  and `python3 scripts/secret_guard.py --staged` found no issues or
  unscanned files. `git add -- bindings.py engine.py runtime.py server.py suite_discovery.py test_suite_workflow.py`
  and `git commit -m "Compile v1 workflows and verify result handoffs across restart"`
  saved the six files at `5883149`. `git rev-parse HEAD` and
  `git status --short --branch` confirmed the commit and a clean tree.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  Only this step file changed for evidence. The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/07-compose.md` and
  `git commit -m "Record workflow composition checks for step 07"`.
  Use `git diff --name-only d1a9fb5 HEAD` to check both commits.

## Resume notes

Archive seed handoff for step 10. In `archive_mcp/host.py`, `Host.call`
raises `Rejected('conversion_failed')` for mixed Pandoc lines in either
text or structured results. This happens before the engine receives the
native data. The synthetic test confirms that no file gets a receipt.
Keep this failure. Give the caller private access to the bounded failed
return so it can project the individual items. Keep the text out of public
errors and receipts. Do not retry the write. Check both forms in the seed.

Step 05b owns the other native result shapes. Unknown shapes block v1
handoffs. For multi-item output, a host receipt alone cannot link each
file to an item. The view omits that association. The host still checks
each output and requires an explicit file reference.
