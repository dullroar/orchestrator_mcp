---
id: 08-image-seeds
status: pending
depends_on: [05b-result-coverage, 06-webp-proof, 07-compose]
requirements: [S2, S3, S4, S6]
touches:
  - plans/mcp-suite-contracts/seeds/vips_mcp/**
  - plans/mcp-suite-contracts/seeds/metadata_mcp/**
  - test_image_seeds.py
lane: none
agent: codex
gate: python3 -m unittest -v test_image_seeds
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Prepare the image and metadata child plans

## Change

Prepare two complete child plans named `suite-contracts-v1` under the listed
seed folders. Use each target's own template, requirement IDs, test-level
rules, pending steps, narrow touches, gates and empty evidence. Include
shared discovery and compatibility tests in both. Use owned native readers
and writers. Do not edit a sibling checkout or duplicate its policy logic.

- VIPS owns checked encoding, orientation, sample equality and the final
  post-transfer pixel verification. Keep existing checked conversions
  metadata-free. Preserve the GIF inspection exception and frame limits.
- Metadata owns source inventory, support by field and block, preview-bound
  transfer to a new file, independent embedded read-back and privacy checks.
  A selected XMP copy or the existing sidecar check alone cannot satisfy S6.
- Share only the versioned proof schema and synthetic examples from 06.
  Specify how a single-root workflow stages two verified inputs. Do not
  loosen the root rule. Define the refusal path when safe staging is absent.

Test both seeds with their actual target parsers and preflight in disposable
copies. Check the complete gate text and the protected negative cases.

## Done when

Both seeds parse and have a ready first step. The tests reject a seed with
a missing read-back, a pixel-only approval, a widened permission or a
weakened existing test. Neither seed touches originals or enables removal.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
