---
id: 01-discovery
status: pending
depends_on: []
touches:
  - plans/AGENTS.md
  - server.py
  - suite_advertise.py
  - suite_descriptors.py
  - test_suite_discovery.py
lane: none
requirements: [R1, R2]
gate: python3 scripts/build_indexes.py && python3 scripts/check_context.py && .venv/bin/python -m unittest -v test_suite_discovery test_jobs test_album_spaces test_fs_policy
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Extend archive discovery

## Change

Run `python3 scripts/build_indexes.py`. Implement [R1 and R2](../spec.md).
Copy `fixtures/suite_advertise.py` unchanged to `suite_advertise.py`.
Put `fixtures/descriptors.json` in `suite_descriptors.py` as a constant.
Embed fixed expectations from `fixtures/discovery.json` in the new test.

Match both schemas exactly. Keep the guarded size limit, filesystem
scope and native errors. Check raw keys and types before SDK coercion.
Pass only supplied discovery fields to `page`. Use public ID `archive`,
the live schema pairs from tools/list and the negotiated protocol.
Do not probe files or backends for v1. Reject unknown fields, booleans
as numbers, unsupported versions and a filter without a version.

## Done when

Use real stdio. Compare the old response and the filtered example.
Recompute every digest. Check all one-item pages through null. Test
a same-count swap and a schema change at the same version. Require
`stale_cursor` on restart, after 300 seconds and after a query change.
Test private value redaction and both extraction paths in R2. Keep the
existing smoke assertions and all platform diagnostics.

## Record

Record the gate, result, revision, date and skips in evidence.
Keep the gate, scope, seed fixtures and existing assertions intact.

## Resume notes

(none)
