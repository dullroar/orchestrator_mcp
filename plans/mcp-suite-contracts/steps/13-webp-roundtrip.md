---
id: 13-webp-roundtrip
status: pending
depends_on: [12-live-contracts]
requirements: [S4, S5, S6]
touches:
  - suite_webp.py
  - test_suite_webp.py
  - webp_proof.py
  - test_webp_proof.py
  - suite_live.py
lane: peer-wave
agent: codex
gate: python3 suite_webp.py verify --wave peers
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Exercise the WebP proof end to end

## Change

Use 06, 08 and the candidate loader in 12. Build a small tagged still
with a supported layout. Capture its private inventory. Preview transfer,
stage the pixel-checked file, bind approval to the exact candidate, then
read back embedded values and blocks from the final WebP. Compare decoded
pixels again after the last write. Independently reopen the source and
destination. Assert that source bytes and original metadata are unchanged.

Run each S6 negative case separately. Include the current metadata-free
`lossless_checked` return, a valid sidecar with a stripped WebP, missing
subseconds, an offset change, altered transparent RGB, profile mismatch,
a stale preview, a changed tag after verification and an unreadable block.
On failure leave no promoted result. Record only synthetic hashes, counts
and bounded reasons. Do not relax the decision table or its existing tests.

## Done when

The live supported example earns review eligibility, every counterexample
holds and the original remains unchanged. Refuse a reader that reports only
the prior sidecar. A missing backend or unverifiable required field fails
this step. No code path deletes or replaces a file.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
