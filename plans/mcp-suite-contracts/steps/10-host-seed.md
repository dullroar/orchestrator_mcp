---
id: 10-host-seed
status: pending
depends_on: [08-image-seeds, 09-domain-seeds]
requirements: [S1, S2, S3, S4, S5, S6]
touches:
  - plans/mcp-suite-contracts/seeds/archive_mcp/**
  - plans/mcp-suite-contracts/waves/peers.tsv
  - plans/mcp-suite-contracts/tools/check_wave.py
  - test_wave.py
lane: none
agent: codex
gate: python3 -m unittest -v test_wave
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Complete the reviewed registry and wave definition

## Change

Prepare the archive child seed named `suite-contracts-v1`. Include archive
discovery, the explicit policy entries for all proposed additions and the
consumer route checks. Keep the registry in archive. Preserve all old
entries, extraction tokens, grant handling, aliases and private deadlines.
Test the difference between cached routes and explicit recovery flags.
Check shared filesystem rules on all peer fixtures without copying over
platform-specific diagnostics.

Create `waves/peers.tsv` relative to this plan. Use literal tabs and header
`repo, base, child_plan, mode, source, run` in that order. Use the seven
peer repo names from the baseline, main, suite-contracts-v1, seed,
`seeds/<repo>` and yes. Keep the parent out. Use the current runner's
manifest reader and ready checks. Validate all seeds, including the original
step gates and target test levels. Check a mutated seed and duplicate target.

Implement `tools/check_wave.py` to verify the exact fan-out heads and build a
private candidate checkout parent for 12. Read the final plan heads after
`fanout.py verify`. Check each full SHA, status and evidence. Never use a
seed branch as the completed child. Resolve each interpreter explicitly.
Reject stale, dirty or overlapping paths. Never push or provision here.

## Done when

Seven seeds and seven distinct rows pass the runner's read-only checks.
An unclassified route, mismatched target, changed base or altered gate fails
the tests. The harness can stage a synthetic clean head without writing
outside a private temporary area.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
