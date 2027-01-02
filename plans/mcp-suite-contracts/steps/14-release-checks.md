---
id: 14-release-checks
status: pending
depends_on: [13-webp-roundtrip]
requirements: [S1, S2, S3, S4, S5, S6]
touches:
  - README.md
  - docs/README.md
  - docs/suite-contracts.md
  - test_suite_examples.py
  - suite_live.py
  - plans/mcp-suite-contracts/records/acceptance.md
lane: peer-wave
agent: codex
gate: python3 suite_live.py acceptance --wave peers
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC at fa92e515f8f3cd9fc3dcdba49c9031579639eefb - python3 suite_live.py acceptance --wave peers - exit 0, no skips"
---

# Prove compatibility and document the rollout

## Change

Write the native-to-v1 migration table and runnable examples for all eight
servers. Test examples through their public parsers. Use the fixed tasks
in [acceptance](../spec.md#acceptance) with native discovery and with v1.
Record correct first selections, initial argument validity, extra calls,
clarification and unsafe choices. Include a stale direct client and an old
host with newer peers. Show how to restore the prior working revisions.

The acceptance command must include verified child identities, the live
checks from 12, the independent WebP proof from 13 and the example tests.
Record public revisions, changed keys, results, skips, unresolved exceptions
and rollback order. Do not check in runtime paths or private results.
Before release, the operator must compare each merged tree with its reviewed
candidate and run the same matrix on the published revisions. A new pin
requires fresh CI. Keep old syntax until a separate reviewed retirement.

## Done when

Each S1–S6 row has positive and negative evidence. All baseline routes and
legacy calls still work. Every proposed addition has a tested policy.
The examples make no automatic deletion decision. The parent remains
subject to the full and hosted gates in the plan.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### Commands and results

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `a0e9434`.
  `date -u` gave 2027-01-02 UTC.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
  `python3 plans/mcp-suite-contracts/tools/check_wave.py verify`
  returned the seven heads in [the record](../records/acceptance.md).
- `cat`, `head`, `tail`, `wc -l`, `sed`, `rg`, `git show`,
  `git -C "$REPOS_ROOT/archive_mcp" show`, `git -C` with `grep` on
  archive and FFmpeg, and `python3 -c` and `python3 -B -c` probes
  checked the instructions, environment, old host, policies, roles,
  schemas, fixture calls and guide. Some searches had no match.
  The first guide probe compiled both forms to the same arguments.
- `timeout 8 python3 -c 'import asyncio,anyio;print(asyncio.run(anyio.to_thread.run_sync(str,1)))'`
  exited 124 inside the sandbox and printed 1 outside.
  `python3 -m unittest -v test_suite_examples` ran three tests with exit 0.
  They included active and archived fixture lookup.
  `python3 -m unittest test_suite_examples test_suite_arguments test_suite_results test_result_coverage test_engine.Jobs.test_approval_lock_output_and_private_results test_engine.Jobs.test_no_source_output_or_state_overlap`
  stalled in the sandbox after 40 tests. `ps -eo pid,ppid,etime,comm --sort=-pid`
  saw only sandbox processes. `pgrep -af` identified the test command.
  `kill -TERM` stopped that process with exit 143. The same test command
  ran all 42 tests outside the sandbox with exit 0.
- Focused `timeout 200 python3 -B -c` probes ran outside the sandbox.
  They staged `suite_live.candidates("peers")` before importing the host.
  The first checked `legacy`, `old_host` and `live_examples`.
  The public schema accepted JPEG for the video grid. The native call
  returned `ffmpeg.create_contact_sheet.invalid_input`. The peer requires
  PNG. Both guide forms now use PNG. The direct replay and the final
  planned `live_examples` probe each exited 0.
- `python3 suite_live.py acceptance --wave peers` ran once outside the
  sandbox before the implementation commit. It exited 0 in about
  178 seconds including launch and polling.
  The [compatibility record](../records/acceptance.md) gives the results,
  limits and release checks. No required check skipped. The driver owns
  the repeat under load and the full level. The operator owns the
  published replay and hosted verification.
- `git diff --stat`, `git diff README.md`, `git diff suite_live.py`,
  `git status --porcelain`, `git diff --name-only` and `git diff --check`
  checked scope and whitespace. `python3 scripts/secret_guard.py --paths README.md docs/README.md docs/suite-contracts.md suite_live.py test_suite_examples.py`
  found no issues. `python3 scripts/check_context.py` reported five checks OK.
  `git add -- README.md docs/README.md docs/suite-contracts.md suite_live.py test_suite_examples.py`
  staged the implementation. Git used the linked index outside the sandbox.
  `git diff --cached --check`, `git diff --cached --stat` and
  `python3 scripts/secret_guard.py --staged` checked both commits.
  `git commit -m "Check suite compatibility and replay native and v1 guide examples"`
  saved `fa92e51`.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/records/acceptance.md plans/mcp-suite-contracts/steps/14-release-checks.md`
  and `git commit -m "Record step 14 compatibility evidence"`.
  Check both commits with `git diff --check a0e9434 HEAD`,
  `git diff --name-only a0e9434 HEAD` and `git status --short --branch`.

## Resume notes

The operator checked the hosted results and compared the Git trees.
Use these public identifiers in the release record. The PR heads include
the archived plans. The published commits are squash merges. Keep the
wave evidence distinct. The separate release replay is an operator
check after the coordinator passes. Claim only outcomes actually run.

| Peer | Tested PR head | Published revision |
| --- | --- | --- |
| archive_mcp | 240e3503a6796928345b7a2b75f7afe6b84e5389 | 1d3b7d2e4aae7dc3020be787361209c0c935915b |
| ffmpeg_mcp | e34da3f37b3c0de4e3248d7b5efe02544f1f14e5 | a44c334bfb60fd5d821b88ea2d515c4a9741c967 |
| gpx_mcp | 510c72cf6cf6912c074a268ee527b70107349a6f | cd6f492babe86e2687a6922de483f1adb92cdb2d |
| mbox_mcp | 6ae38036eeafc4522f4b3dd9421234ff2441b2f8 | 9486eb2b6855cfd983d81b8424b8c31e3d169ab5 |
| metadata_mcp | ad416b7fd0e9c2ea5feebf36e04338753df5767c | 92a98ce366ad71f94d5f6cd1f04fbbf1036bb466 |
| pandoc_mcp | 61cb64f407b5072c84ba483209207e319d7bcb3e | 9bf1b7e58a216056fa1c869eb6a0e0dd85bad202 |
| vips_mcp | 5255343921e70d5cca9d1db881d45e487b741b6d | 8c7d752a73846ab3da8e7acb8cf70f7ca3805112 |
