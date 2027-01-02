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
evidence: "2027-01-02 UTC, 72fd2554d03b916b5b4b70bb2428ab47745b320d, python3 suite_webp.py verify --wave peers, exit 0, 15 tests, 7 verified scopes, 23 holds, no skips."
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

### S4, S5 and S6 evidence

The gate ran once before the implementation commit. It took 15.78 seconds.
The loader checked all seven wave revisions from step 12. The live calls
used these revisions.

| Repository | Wave revision |
| --- | --- |
| archive_mcp | `5172586e3ef4e46479e081819a9a305648f23bf8` |
| metadata_mcp | `56b78a4bc3bbb335f736663f6da1eb8296027dd7` |
| vips_mcp | `47f5a6f1ed82eccbe2086ff0dbdeb5bb567d60f9` |

- The synthetic `tagged_still` PNG had three pixels. One was fully
  transparent. The host checked both grants and the file receipts.
  It copied each pair to a new private root. It checked the copies and
  original files before and after each call.
- `file_metadata.inspect_file` and `file_metadata.inventory_webp_source`
  checked the source. The host compared nine fields and both raw
  blocks with the fixture. GPS was absent. `file_metadata.preserve_metadata`
  made a private record after preview. `file_metadata.verify_metadata_record`
  checked it. Both file hashes matched.
- `vips.get_info`, `vips.convert_image` and `vips.verify_webp_pixels`
  checked the stage. `file_metadata.transfer_webp_metadata` refused a
  changed destination. It wrote one private file for the approved preview.
  `file_metadata.verify_webp_metadata` and `vips.verify_webp_pixels`
  reopened the final pair. EXIF, XMP and all 12 RGBA samples matched.
  The host checked the original inventory and both file identities again.
  The decision was `eligible_for_review`. No file was promoted.
- The gate checked each name in `test_suite_webp.EXPECTED_HOLDS`.
  The 23 holds include two host evidence checks for a stale digest
  and a reader that claimed the sidecar as its source. The live stale
  preview returned `conflict` without a write. A stripped file had
  matching pixels and a valid record. Its embedded fields were absent.
  Its hash differed from the approved final hash. Separate files tested
  tag changes after verification and a change to transparent RGB.
- The GPS loss case used a second source with both coordinates.
  The peer reports two value hashes for GPS. The current decision table
  accepts one hash for each field except keywords. Keep GPS preservation
  on hold. This run claims no positive GPS result. The decision table
  and its tests did not change.

### Commands and results

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `ecb3fee`.
  `date -u` gave 2027-01-02. `printenv REPOS_ROOT RALPH_WORK` and
  `which python3` confirmed the runner settings.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
  `python3 plans/mcp-suite-contracts/tools/check_wave.py verify`
  returned all seven heads.
- `cat`, `head`, `sed`, `rg`, `wc -l`, `git -C` with `ls-tree`,
  `grep` and `show` traced the instructions, host and peer code.
  Some searches had no match. The two new modules did not exist.
  Both registered `list_roots` calls succeeded. The registered tools
  did not list the new readers. The live tests used the pinned peers.
- `timeout 8 python3 -c 'import asyncio,anyio;print(asyncio.run(anyio.to_thread.run_sync(str,1)))'`
  exited 124 in the sandbox. It printed 1 outside. The live probes and
  gate ran outside the sandbox. `python3 -c` found no Pillow in the
  parent. The VIPS interpreter's `-c` probe created an ICC profile.
  `python3 -B -c` probes checked the fixture keys, sizes and cold import.
- Focused `python3 -B -c` calls ran `suite_webp.verify` with
  `suite_live.candidates("peers")`. The first check rejected the wrong
  peer revision. A cold import loaded the host before candidate setup.
  Deferring the proof import fixed it. The stripped control first
  expected a current pixel receipt. The final hash check correctly
  reported `stale_readback`. The test now checks this and sample equality.
  The next probe confirmed 16 holds. Additional fixtures for a malformed
  thumbnail and conflicting titles returned `unreadable`. A JPEG with
  a JFXX thumbnail and conflicting EXIF and XMP rights in a separate
  WebP gave specific refusals. The last probe confirmed 23 holds.
- `python3 -m unittest -v test_suite_webp test_webp_proof` ran 15 tests.
  `python3 -m unittest -v test_suite_webp` ran three tests. Both exited 0.
  The unchanged gate `python3 suite_webp.py verify --wave peers` exited 0.
  No check skipped. The driver owns the repeat under load and full level.
- `python3 scripts/secret_guard.py --paths suite_webp.py test_suite_webp.py`
  found no issues. `git add -- suite_webp.py test_suite_webp.py` staged
  the two files. `git diff --check`, `git diff --cached --check`,
  `git diff --cached --stat` and `python3 scripts/secret_guard.py --staged`
  confirmed scope, whitespace and zero findings or unscanned files.
  `git commit -m "Verify private WebP transfers with live pixel and metadata readers"`
  saved `72fd255`. Git used the linked index outside the sandbox.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/13-webp-roundtrip.md`
  and `git commit -m "Record step 13 WebP verification evidence"`.
  Check both commits with `git diff --check ecb3fee HEAD`,
  `git diff --name-only ecb3fee HEAD` and `git status --short --branch`.

## Resume notes

(none)
