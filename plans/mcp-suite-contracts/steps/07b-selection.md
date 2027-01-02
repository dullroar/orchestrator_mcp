---
id: 07b-selection
status: pending
depends_on: [07-compose]
requirements: [S3, S5]
touches:
  - bindings.py
  - engine.py
  - suite_arguments.py
  - test_suite_selection.py
  - test_suite_workflow.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_selection test_suite_workflow test_suite_arguments test_engine
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Bind directory selections before approving v1 steps

## Change

In 07, manifest skips directories. A v1 scan can then process different
files under the same approved directory. In particular, check the
`vips.prepare_image_batch` limit and the metadata and archive directory
roles against actual peer selectors in REPOS_ROOT.

Pin eligible file membership and bytes for v1 directory inputs if they
can be selected safely with the existing grants. Use the existing
manifest and artifact checks. Keep native calls working and preserve
their semantics. Respect exact directory scope, recursion, filters and
resource limits. Never broaden the scan, follow links, read hidden files
or hydrate placeholders. If the native selection cannot be bounded or
reliably reproduced, reject that v1 request before approval with a
specific code. Document the exact limitation in the step. Do not silently
approve an unbound directory. Keep literal files and glob handling safe.
Do not change the baseline, registry, fixtures or other repositories.

## Done when

Prove with synthetic fixtures that an eligible directory file changed,
added or removed after planning stops run, resume and verification.
Prove that a bounded, unchanged supported selection succeeds. Cover
selection limits, symlinks, hidden paths, nonmatching files and subfolders.
Check native workflow and existing v1 tests unchanged. Use only private
test trees. Preserve disjoint roots and no-overwrite checks.

## Record

Record the unchanged gate, result, date and revision in evidence.

## Resume notes

(none)
