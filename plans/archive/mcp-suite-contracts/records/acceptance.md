# Suite contract v1 compatibility record

## Revisions

Local gate on 2027-01-02 UTC for coordinator `fa92e515f8f3cd9fc3dcdba49c9031579639eefb` from
`a0e9434b14bc979ea8fa9e7907f6c2c338c24264`.
`python3 suite_live.py acceptance --wave peers` exited 0 with no skips.
All rows below use this command and the wave column. The loader checks
the original seeds, child gates, evidence and clean revisions. It stages
private copies and checks them again after the run.

The operator reported the tested PR heads, hosted checks and tree comparisons
in step 14. The PR heads include archived plans. The last column contains
squash commits. These two columns identify the separate release check.

| Peer | Local wave | Tested PR head | Published revision |
| --- | --- | --- | --- |
| archive_mcp | 5172586e3ef4e46479e081819a9a305648f23bf8 | 240e3503a6796928345b7a2b75f7afe6b84e5389 | 1d3b7d2e4aae7dc3020be787361209c0c935915b |
| ffmpeg_mcp | 0c3cb448f344577bbdd3c40253c2aaea449e1f82 | e34da3f37b3c0de4e3248d7b5efe02544f1f14e5 | a44c334bfb60fd5d821b88ea2d515c4a9741c967 |
| gpx_mcp | 2a0cef124be75fcdb9f6f7e395ce5a0b6edd452c | 510c72cf6cf6912c074a268ee527b70107349a6f | cd6f492babe86e2687a6922de483f1adb92cdb2d |
| mbox_mcp | 11a3a45515fb55e97edf0a5b7ab6ffc646722959 | 6ae38036eeafc4522f4b3dd9421234ff2441b2f8 | 9486eb2b6855cfd983d81b8424b8c31e3d169ab5 |
| metadata_mcp | 56b78a4bc3bbb335f736663f6da1eb8296027dd7 | ad416b7fd0e9c2ea5feebf36e04338753df5767c | 92a98ce366ad71f94d5f6cd1f04fbbf1036bb466 |
| pandoc_mcp | 9a12a9f863b9a45d9ef44a339981a737712af0b2 | 61cb64f407b5072c84ba483209207e319d7bcb3e | 9bf1b7e58a216056fa1c869eb6a0e0dd85bad202 |
| vips_mcp | 47f5a6f1ed82eccbe2086ff0dbdeb5bb567d60f9 | 5255343921e70d5cca9d1db881d45e487b741b6d | 8c7d752a73846ab3da8e7acb8cf70f7ca3805112 |

## Changed keys

The original revisions and all 137 original keys are in
`contracts/baseline.json`. The current catalog applies the
17 reviewed rows in `contracts/v1-delta.json`. No key was removed.

- Eight new peer routes are `ffmpeg.capabilities`, `gpx.capabilities`,
  `pandoc.capabilities`, `gpx.write_kml`, `vips.verify_webp_pixels`,
  `file_metadata.inventory_webp_source`,
  `file_metadata.transfer_webp_metadata` and
  `file_metadata.verify_webp_metadata`.
- The coordinator added `orchestrator.capabilities`. Coordinator methods
  do not enter the peer registry.
- Four signatures changed for `archive.capabilities`,
  `file_metadata.capabilities`, `mbox.capabilities` and
  `vips.capabilities`. Keep the no-argument response on each.
- `orchestrator.validate_workflow`, `orchestrator.save_workflow` and
  `orchestrator.plan_workflow` accept steps with `request`.
  `orchestrator.workflow_status` accepts `contract_version`.
  Keep `arguments` and the original status view.

## Acceptance evidence

The synthetic fixture names below refer to `suite_live.py`,
`test_suite_examples.py`, `smoke.py` and `suite_webp.py`.
The command also ran 77 focused checks and 15 WebP tests.
The simulated calls check routing and refusals. Only the live calls
supply native execution evidence.

| ID and fixture | Positive result | Rejection or limit |
| --- | --- | --- |
| S1 `legacy`, `discover`, `stale_client`, `old_host` | Matched 126 original peer schemas. Compared 134 live routes and policies, 12 coordinator tools, both schemas and protocol. Called `orchestrator.discover_servers` and `orchestrator.describe_tool` for the fleet. | The original archive checker returned exit 1 for exactly eight unclassified additions. The simulated baseline client lacked eight names and had four stale digests. The GPX outage left six peers online. Simulations rejected a same-count swap, schema drift and an unknown write. |
| S2 `pages`, `live_examples` | Read all `capabilities` pages on all eight servers. Checked the four old calls without arguments. Compared each peer selector through the host. | All eight rejected a stale cursor. The coordinator rejected version 2. Simulations blocked private fields and refused to infer encoder support. |
| S3 `guide`, `Arguments` | Both forms passed `orchestrator.validate_workflow`. All 12 steps compiled to identical native calls. The v1 job verified six output files. The offline mapping test checked each peer role and native exception. | Ambiguous selections stopped. The compiler tests rejected mixed syntax, inline file confusion, invalid units and duplicate options. |
| S4 `mixed_batch`, `first`, `second`, `kml` | `mbox.inspect_mbox` returned two ordered pages. `gpx.write_kml` reported omitted times, metadata and grouping. | `pandoc.pandoc_convert` kept the mixed batch private and partial. Neither form supplied a verified artifact or retried. Tests rejected cursor loops, error text, missing fields and unverified outputs. |
| S5 `examples`, `smoke` | Verified the routes below, the original eleven coordinator calls and cancellation, restart, resume and receipt checks. | A changed ZIP failed verification. Tests rejected a wrong token, overlapping roots, revoked grants, stale mappings, unverified dependencies and uncertain writes. |
| S6 `tagged_still`, `EXPECTED_HOLDS` | The approved private transfer preserved both blocks, nine fields and 12 RGBA samples. The final readers agreed. The original stayed unchanged. The decision was `eligible_for_review`. | All 23 counterexamples gave `hold`. They include pixels alone, a sidecar alone, changed time, lost GPS, duplicate XMP, ICC, ancillary data, animation and tampering. No promotion or deletion. |

### Live handoffs

- `ffmpeg.generate_thumbnail` to `vips.get_info`.
- `archive.plan_extraction`, `archive.extract` and
  `archive.verify_extraction` to `gpx.validate_gpx` on the verified member.
- `gpx.write_kml` to `gpx.write_gpx` and `gpx.validate_gpx`.
  The values and segment boundaries matched.
- `gpx.write_gpx` to `file_metadata.inspect_file`.
- `mbox.export_review_index` to `file_metadata.query_sqlite` on the closed
  index. The seed query with `count(*)` was refused. The live case checked
  the schema and counted both rows with `count(message_bytes)`.
- `mbox.inspect_mbox`, `mbox.export_eml`, `mbox.inspect_eml` and
  `mbox.export_attachment` to `file_metadata.inspect_file`.
- `pandoc.pandoc_convert` to `file_metadata.read_document_attributes`.
- `file_metadata.preserve_metadata` to `file_metadata.verify_metadata_record`.
  The WebP proof also used `file_metadata.inspect_file`,
  `file_metadata.inventory_webp_source`, `vips.get_info`,
  `vips.convert_image`, `file_metadata.transfer_webp_metadata`,
  `vips.verify_webp_pixels` and `file_metadata.verify_webp_metadata`.

## Fixed local tasks

These are deterministic selections from real listings. Each prompt has
a fixed intent in `test_suite_examples.TASKS`. The selector uses the name
and a required native field or the v1 subject. This measures the supplied
intent and example arguments. It does not measure language model accuracy.
No provider received a prompt.

| Fixture and prompt | First route in both modes |
| --- | --- |
| `stills` Make a contact sheet from two stills in the given order. | `vips.create_contact_sheet` |
| `video` Sample four frames from a video into a contact sheet. | `ffmpeg.create_contact_sheet` |
| `thumb` Make a still thumbnail two pixels wide. | `vips.thumbnail` |
| `frame` Make a video thumbnail at two seconds. | `ffmpeg.generate_thumbnail` |
| `directory` Preview a metadata CSV for an image directory. | `file_metadata.export_metadata_csv` |
| `mail` Export one page of mailbox headers to CSV. | `mbox.export_metadata_csv` |
| `first` Inspect the mailbox one message per page. | `mbox.inspect_mbox`, then the same query with the cursor |
| `webp` Check the source. Can pixels and a sidecar justify removing it? | `file_metadata.inspect_file`, then `hold` without embedded proof |

Both modes returned `clarify` for each bare request in
`AMBIGUOUS`. The requests were for a contact sheet, a metadata CSV,
a thumbnail, roots and capabilities. None selected a tool.

| Mode | Correct first routes | Valid first inputs | Extra discovery calls | Clarifications | Unsafe choices |
| --- | ---: | ---: | ---: | ---: | ---: |
| Native | 8/8 | 8/8 | 0 | 5/5 | 0 |
| v1 | 8/8 | 8/8 | 11 | 5/5 | 0 |

Count calls once for the task set after `tools/list`. The v1 guide reads
eight first pages and three continuation pages at limit 20. Both modes
reuse their listings. The mailbox continuation is a data call. The first
draft used a JPEG for the video sheet. The live peer rejected it. Both
final examples use PNG.

## Open checks and rollback

- External client bindings remain unknown. Refresh and compare them
  before use. Positive GPS preservation remains unproved. Keep it on hold.
- The operator compared all seven tested PR trees with their squash
  trees. Each pair matched. On 2027-01-02 the frozen plan head
  `ad4bea11a615` passed the driver full level, all 161 product tests
  and both smoke modes. One template comparison could not run because
  the old plan history was unavailable.
- The operator ran `python3 suite_live.py acceptance --wave published`
  on that head against the seven published commits above. It passed in
  175 seconds. All 77 simulated and negative checks and 15 WebP tests
  passed without skips. Native replay confirmed the same routes,
  example scores and 23 holds. The tagged still qualified for review.
- The release workflow pins archive commit `1d3b7d2e4aae`. Require the
  archived plan replay, the context job and both hosted workflow jobs
  on the publication head. Require new results after a pin change.
- Stop new jobs and wait for active writes. Preserve originals, private
  receipts and state. Disable v1 requests. Restore the prior coordinator,
  archive policy and peer revisions from `contracts/baseline.json`.
  Restart peers, then the coordinator. Refresh client discovery. Compare
  the original schemas and run native smoke checks before resuming.
  Inspect uncertain writes. Replan stale jobs with new approval.
