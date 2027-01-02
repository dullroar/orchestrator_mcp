---
id: 12-live-contracts
status: pending
depends_on: [11-verify-children]
requirements: [S1, S2, S3, S4, S5]
touches:
  - engine.py
  - runtime.py
  - server.py
  - test_result_coverage.py
  - test_domain_seeds.py
  - test_image_seeds.py
  - test_wave.py
  - test_suite_selection.py
  - contracts/v1-delta.json
  - contracts/roles.json
  - contracts/v1.schema.json
  - suite_contract.py
  - suite_catalog.py
  - suite_arguments.py
  - suite_results.py
  - suite_discovery.py
  - bindings.py
  - test_suite_arguments.py
  - test_suite_results.py
  - test_suite_contract.py
  - test_suite_catalog.py
  - test_suite_workflow.py
  - suite_live.py
  - test_suite_live.py
  - smoke.py
  - test_engine.py
  - test_suite_discovery.py
  - plans/mcp-suite-contracts/tools/check_wave.py
lane: peer-wave
agent: codex
gate: python3 suite_live.py verify --wave peers
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC, 7817d1058b2d51c0c657a87254c07d88efec9215, python3 suite_live.py verify --wave peers, exit 0, no skips"
---

# Verify the complete direct and orchestrated routes

## Change

Use the verified heads from 11. Prepare private clean candidate directories
with the correct peer names and versions. Set the repo parent and native
interpreter paths before importing the host. Keep existing sessions isolated.
Launch fresh peers and the parent. Check `tools/list`, v1 discovery,
`describe_tool`, registry policies, host routes and both input and output
schemas for every qualified pair. Compare direct calls and planned calls on
the same synthetic fixtures. Replay the original workflow examples. Keep
the eleven baseline workflow methods and the original receipt checks.

Run video frame to image inspection, ZIP extraction to GPX validation,
mailbox to EML and attachment inspection, closed review index to SQLite
schema, standalone document to attributes, and image to private record.
Check pagination, hashes and grants at each edge. Test legacy peers, one
missing peer, stale policy, a failed batch row, cancellation and restart.
Read-only probes and simulated routes cannot count as native write evidence.
Use explicit fixture approvals only for the named synthetic operations.

Include direct and planned `gpx.write_kml` with a verified KML file
reference into `gpx.write_gpx`. Validate the derivative. Check original
hashes, values, segment boundaries, private warnings and the host policy.
Preserve mixed Pandoc failures as partial results using the bounded
private failure from archive. Test legacy rejection, no retry and public
redaction. Exercise v1 discovery via the archive Host.call selector.
Keep old fixture snapshots separate from approved current descriptors.
Check every advertised policy including privacy and deadline. Use only
the reviewed delta. Keep all earlier negative and baseline tests intact.
Make the candidate loader work with active and archived plan paths
and independently supplied clean published revisions. Preserve the
original wave verification and exact seed and gate checks.

## Done when

Every expected key and schema is accounted for. The live check fails on
equal-count substitution, fixture omission, changed source, stale grant,
incomplete handoff and an unverified file. Report native, simulated and
unavailable cases separately. No required case can skip.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S1 through S5 evidence

The unchanged gate ran once before the implementation commit. It took
about 144 seconds including launch and polling. The driver owns the
repeat, timing under load and the full level. No required case skipped.

| Repository | Verified wave revision |
| --- | --- |
| archive_mcp | `5172586e3ef4e46479e081819a9a305648f23bf8` |
| ffmpeg_mcp | `0c3cb448f344577bbdd3c40253c2aaea449e1f82` |
| gpx_mcp | `2a0cef124be75fcdb9f6f7e395ce5a0b6edd452c` |
| mbox_mcp | `11a3a45515fb55e97edf0a5b7ab6ffc646722959` |
| metadata_mcp | `56b78a4bc3bbb335f736663f6da1eb8296027dd7` |
| pandoc_mcp | `9a12a9f863b9a45d9ef44a339981a737712af0b2` |
| vips_mcp | `47f5a6f1ed82eccbe2086ff0dbdeb5bb567d60f9` |

- Native checks covered 126 original routes from the baseline commits.
  They checked 134 current routes and 12 coordinator tools. The gate
  compared both schemas, protocol, pages, policies and host selectors.
  It called `describe_tool` for each peer operation. The external client
  inventory was unknown.
- `suite_live.py` names the synthetic calls in `examples()`. Direct and
  planned calls checked the frame, GPX and KML values and segments, ZIP
  ledger, mailbox pages, message, PNG attachment, SQLite schema, HTML
  title and private image record. The extraction folder depends on the
  approved root. The host checked the exact member receipt and grants
  before GPX validation. The WebP checks covered the staged read, private
  preview and stale hash refusal. Step 13 owns the final preservation proof.
- A mixed Pandoc write returned two private rows and no verified artifact.
  The legacy job failed. Both jobs refused a retry. The original workflow
  examples checked cancellation, restart, resume and changed output.
- The gate ran 34 simulated and negative checks separately. They include
  the registry dispatch test. The unavailable case used a missing GPX
  interpreter. Six peers stayed online. Neither case supplied write proof.

### Commands and results

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `9ff1615`.
  `date -u` and `date -u +%F` gave 2027-01-02 UTC.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` found
  zero errors and zero notes. `python3 plans/mcp-suite-contracts/tools/check_wave.py verify`
  returned all seven heads.
- `cat`, `ls`, `head`, `sed`, `wc -l`, `rg`, `printenv`, `which python3`,
  `git grep`, `git cat-file`, `git status`, `git rev-parse` and
  `python3 -c` probes traced the host, schemas, tests and peer trees.
  Some searches had no match. A PR head was absent from the published
  archive copy. The operator supplied squash commits. The wave and
  published trees matched outside plans. The release loader pins the full
  published trees. The registered `list_media_formats` returned formats.
  The peer has no clip generator. The test uses a local FFmpeg color source.
- The sandbox catalog probe stalled.
  `timeout 8 python3 -c 'import asyncio,anyio;print(asyncio.run(anyio.to_thread.run_sync(str,1)))'`
  exited 124 there and printed 1 outside. `ps -eo pid,ppid,etime,comm --sort=-pid`
  showed only sandbox processes. `pgrep -af` identified the stalled probe.
  `kill -TERM` stopped it with exit 143. The bounded catalog probe and
  the MCP gates ran outside the sandbox. A fresh listing found nine
  additions and eight changed signatures.
- `python3 -m unittest test_suite_contract test_suite_arguments test_suite_catalog test_result_coverage`
  first found four legacy capability responses without cursors.
  After separating legacy responses, `python3 -m unittest test_suite_contract test_suite_arguments test_suite_catalog test_suite_results test_result_coverage`
  ran 62 tests with exit 0. `python3 -m unittest -v test_suite_live`
  ran four tests with exit 0.
- Bounded `python3 -B -c` probes exercised `workflows`, `mixed_batch`,
  `pages`, `legacy` and the coordinator. SQLite refused the simulated
  seed query `count(*)` and the primary key count. A local SQLite probe
  showed no database name for the first read. The authorizer requires
  the main database. The live case checks the refusal, reads the schema
  and counts both messages with `count(message_bytes)`. The original
  seed still checks its exact query. A resized PNG gave
  `vips.verify_webp_pixels.native_failure`. The minimal RGB attachment
  gave a valid stage and preview. Final probes exited 0.
- `python3 -B -c` loader probes staged and removed seven private published
  copies. They rejected a substituted revision, simulated dirt and a
  changed seed. Use the settings in `suite_live.py` and select
  `--wave published` for the operator replay after the wave is gone.
  The operator owns that separate replay. Loader checks alone do not
  establish live release behavior.

Each original focused command below exited 0 without skips.

| Command | Tests |
| --- | ---: |
| `python3 -m unittest -v test_suite_catalog` | 11 |
| `python3 -m unittest -v test_suite_contract` | 14 |
| `python3 -m unittest -v test_suite_discovery` | 14 |
| `python3 -m unittest -v test_suite_arguments` | 10 |
| `python3 -m unittest -v test_suite_results` | 16 |
| `python3 -m unittest -v test_suite_results test_result_coverage` | 27 |
| `python3 -m unittest -v test_suite_workflow test_engine.Validation` | 21 |
| `python3 -m unittest -v test_suite_selection test_suite_workflow test_suite_arguments test_engine` | 47 before the new grant case, then 48 |
| `python3 -m unittest -v test_image_seeds` | 4 |
| `python3 -m unittest -v test_domain_seeds` | 11 |
| `python3 -m unittest -v test_wave` | 10 |

- `git diff --check`, `git diff --stat`, `git diff --name-only`,
  `git status --porcelain`, `git ls-files --others --exclude-standard`
  and `git diff` checked scope and whitespace. `git config --get core.hooksPath`
  found no override. `python3 scripts/secret_guard.py --paths` checked
  the 22 implementation files. `git add --` staged these paths.
  `git diff --cached --check`, `git diff --cached --stat`, a `python3 -c`
  scope comparison and `python3 scripts/secret_guard.py --staged` found
  no issues. `git commit -m "Verify live peer contracts and receipt-backed workflow handoffs"`
  saved `7817d10`. `git diff --name-only 9ff1615 HEAD` confirmed the files.
  `timeout 150 python3 -B suite_catalog.py check` reported 134 advertised,
  registered and enabled routes, 12 coordinator tools and no problems.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses `git add -- plans/mcp-suite-contracts/steps/12-live-contracts.md`
  and `git commit -m "Record step 12 live contract evidence"`.
  Check both commits with `git diff --check 9ff1615 HEAD` and
  `git status --short --branch`.

## Resume notes

The operator verified the seven peer trees. Use the original wave for
the required gates. Keep the candidates pinned to that evidence. For
the separate release replay, ORCHESTRATOR_REPOS points to clean detached
copies of the published revisions in step 14. REPOS_ROOT is the original
wave location. Its main references still identify the seed bases.
Use the commits for legacy fixtures, not the current working files.
Never change a checkout. Check that each release tree has the exact
peer code, approved plans and revisions. Reject dirty or substituted
copies. Provide a documented way to run all three live checks against
these revisions after the temporary wave is gone. Preserve all checks
on the original wave when it is selected.

A mixed installation confirmed that the GPX addition matches the
write_kml fixture. The WebP roles staged and final match the handoff.
The old discovery roster rejects the additions. With the new archive
policy, the original catalog and discovery tests failed on the old
counts, seed roster and inactive route fixture. The other ten focused
gates passed. Test both 126 original and 134 current routes. Preserve
the original stale and disabled fixtures. Keep that refusal for
unknown changes. Use the reviewed delta and compare every policy and
both schemas. Keep old queries and legacy snapshots separate.
