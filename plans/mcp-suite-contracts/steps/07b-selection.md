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
evidence: "2027-01-02 UTC, f92fd50194c0ea23a8415494a3c4595e2f9d1cda, python3 -m unittest -v test_suite_selection test_suite_workflow test_suite_arguments test_engine, exit 0, 47 tests, 32.604 seconds, no skips."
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

### Selection limits

- The host checks the grants before it selects files. It stores each
  selected file in the source manifest. It checks membership again before
  and after dispatch. It compares the returned paths and checks the bytes.
  The CSV peer returns only a file count. The host checks that count and
  the source manifest. These checks do not lock the source tree.
- `vips.prepare_image_batch` uses one directory level. It tests the first
  12 bytes for known signatures. A known image suffix also selects a bad
  file for a peer error. The limits are 4096 entries, 32 files or the
  lower live file limit, and 64 MiB per file. The peer checks decoded
  pixels, format support and output conflicts.
- `file_metadata.audit_sensitive_metadata`, `export_metadata_csv`,
  `find_inconsistent_metadata`, `find_missing_metadata` and
  `inventory_document_metadata` use the bounded metadata scan. Depth 0
  selects direct files. Depth 1 or 2 adds that many folder levels.
  The scan takes up to 500 entries, 100 files, 64 MiB per file and
  256 MiB in all. The document reader accepts Markdown and HTML up to
  2 MiB. Other document suffixes block approval with `unsupported_document`.
  The peer hides the paths of named read-only roots. If the host cannot
  exclude those trees, it stops with `unbound_metadata_aliases`.
- Empty selections, unsafe names, links, offline files and excess counts
  or sizes stop approval. Hidden, protected and system entries count
  toward the entry limit. The scan skips their contents.
- `unsupported_directory_selection` blocks v1 `archive.inventory`, even
  with the implicit source root, and `file_metadata.inventory_suffixes`
  and `largest_files`. These tools use file attributes only. Hashing
  would read file contents. Archive also pages its recursive walk.
  The same code blocks `file_metadata.audit_metadata`. Its cursor,
  response size, byte budget and deadline determine the page. The host
  cannot predict its exact files before approval. Native calls still
  use the peer selectors.

### Commands and results

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `36025d3`.
  `date -u` gave 2027-01-02. `printenv REPOS_ROOT` confirmed the peer
  checkout parent. `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `cat`, `head`, `sed` and `rg` traced the instructions, plan, schemas,
  compiler, manifest, host, tests and native selectors. Two read-only
  `python3 -c` queries listed directory roles and VIPS schema fields.
  `git -C "$REPOS_ROOT"/<peer> rev-parse HEAD` identified the sources.
  These were `vips_mcp` at `8bd825e46b123520d260a7174363db0f7bfd3ed1`,
  `metadata_mcp` at `845d39b592986d161d36fba89748cd3f14c9cd06` and
  `archive_mcp` at `0aa2c8645bb8bd8eb17fab0edf0e073bbf730987`.
- `timeout 5 python3 -c 'import asyncio; asyncio.run(asyncio.to_thread(int,"5"))'`
  exited 124 in the sandbox and 0 outside it. The tests ran outside it.
  `python3 -m unittest test_suite_selection` ran 8 tests, then 10 after
  the added cases. Both runs exited 0.
  `python3 -m unittest test_suite_selection.Selection.test_bounded_metadata_depth_files_and_entries`
  ran one test after the CSV checks changed and exited 0.
  The gate in `evidence` ran once. No test skipped. The new tests used
  private trees and synthetic peers. The driver owns the full level.
- `git diff -- bindings.py engine.py`, `git diff engine.py`,
  `git diff --stat`, `git diff --check`, `git diff --cached --stat` and
  `git diff --cached --check` confirmed scope and clean whitespace.
  `git add -- bindings.py engine.py test_suite_selection.py test_suite_workflow.py`
  staged the implementation. `python3 scripts/secret_guard.py --staged`
  found no issues or unscanned files.
  `git commit -m "Bind bounded v1 directory scans to approved files and digests"`
  saved `f92fd50`. The branch was clean after the commit.
- `python3 scripts/build_indexes.py` left all indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/07b-selection.md` and
  `git commit -m "Record directory selection checks for step 07b"`.
  Check both commits with `git diff --name-only 36025d3 HEAD`,
  `git diff --check 36025d3 HEAD` and `git status --short --branch`.

## Resume notes

(none)
