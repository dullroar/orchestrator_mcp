---
id: 05b-result-coverage
status: pending
depends_on: [05-results]
requirements: [S1, S4, S5]
touches:
  - suite_results.py
  - test_result_coverage.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_results test_result_coverage
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC at 4e57672. python3 -m unittest -v test_suite_results test_result_coverage ran 27 tests, exit 0, no skips."
---

# Complete the native result contracts

## Change

Step 05 covers the examples. Other valid operations still reach
`unknown_result`, including ordinary exports and probes. This prevents
valid v1 handoffs. Close this gap for the original qualified roster in
`contracts/baseline.json`. Keep the public functions, status meanings
and tests of 05 intact. Step 07 integrates those functions in parallel.

Trace the real return shapes in the peer code under `REPOS_ROOT`. Use
only synthetic data. Check the archive host wrappers too. Group handlers
only where the native evidence is the same. Use operation-specific
required fields, discriminators and types. Check nested failures, counts,
incomplete scans, mixed batches, native preview and apply, terminal pages,
private result wrappers and action-specific statuses. Preserve proof limits.
A bare success flag cannot certify a file or authorize a handoff.
Do not accept arbitrary dictionaries or unchecked free text.

## Done when

For each original qualified identity test a representative successful or
preview return against the real native shape and a malformed or failed
return. Include the eleven coordinator results as private projections
only. Do not dispatch the coordinator. Compare exact example keys with
the original roster. Preserve the missing-field, partial, unknown-shape,
oversize, no-retry and public redaction checks. State any limitations.
Use local unit tests with no live peers. Step 12 handles the new operations
and the actual live handoffs.

## S1, S4 and S5 evidence

Implementation commit `4e57672f1538558ab1889aa34ef2bd9a3076f964`.

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` identified a clean step branch at `d1a9fb5`.
  `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` reported
  zero errors and zero notes.
- `cat`, `head`, `tail`, `ls`, `sed`, `rg` and `wc -l` checked the plan,
  baseline, validators, callers, seven peer implementations, archive host
  and tests. One search had a shell quote error. The corrected search
  found the host wrappers. A search for local definitions in `runtime.py`
  found no match. Read-only `python3 -c` queries checked the catalog,
  continuation fields, effects and string wrappers.
- A `python3 -c` probe at the base rejected valid metadata version,
  GPX write and archive progress results. It accepted an inspection
  with only a file name and a success flag. The new tests cover these cases.
- `python3 -m unittest test_suite_results` ran 16 tests twice. The first
  run had one failure. The vocabulary uses the effect `preview` for
  metadata writes. The second run exited 0 after the correction.
- `python3 -m unittest test_result_coverage` ran 2, 10 and 11 tests as
  coverage grew. Each run exited 0. The examples match all 137 original
  qualified names. Each has a native example and a missing-field test.
  The successful recovery preview has limited evidence and stays partial.
- `python3 -m unittest test_result_coverage test_suite_results` ran 26
  tests and exited 0. Two read-only `python3 -c` probes replaced nested
  values with null, lists, objects and booleans. No exception escaped in
  6284 and 6292 variants. This check only tests exception handling.
- The unchanged gate `python3 -m unittest -v test_suite_results test_result_coverage`
  ran once. It exited 0 with 27 tests in 0.737 seconds, 1.90 seconds
  overall. No test skipped.
- `python3 scripts/secret_guard.py --paths suite_results.py test_result_coverage.py`
  and `python3 scripts/secret_guard.py --staged` reported zero findings
  and zero unscanned files. `git diff --stat`, `git diff --numstat`,
  `git diff --check`, `git diff --cached --stat` and
  `git diff --cached --check` confirmed scope and clean whitespace.
- `git add -- suite_results.py test_result_coverage.py` exited 128
  because the linked Git index was read-only. The same command outside
  the sandbox exited 0.
  `git commit -m "Validate native results for all 137 baseline MCP operations"`
  created `4e57672`. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --name-only d1a9fb5 HEAD` confirmed the commit, a clean
  tree and the two implementation files.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/05b-result-coverage.md`
  and `git commit -m "Record native result coverage checks for step 05b"`.
  The final scope check uses `git diff --name-only d1a9fb5 HEAD`.

### Limits

The examples use synthetic values. They check the fields that determine
the result. They do not test each native option. The coordinator results
are private. A start or cancel response confirms the request only.
A workflow status wrapper has no producer identity for its private payload.
Check the producer result and host receipt separately before a handoff.
Inline Pandoc output without an outcome marker remains unknown.
The archive host can reject a mixed Pandoc batch before projection.
Step 07 owns integration. Step 12 checks live handoffs and new operations.
The driver owns the full suite and timing under load.

## Resume notes

(none)
