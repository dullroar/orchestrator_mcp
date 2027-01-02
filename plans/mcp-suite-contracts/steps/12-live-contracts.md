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
evidence: ""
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
