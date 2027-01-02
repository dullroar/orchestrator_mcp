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
evidence: ""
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

## Resume notes

(none)
