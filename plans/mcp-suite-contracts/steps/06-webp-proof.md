---
id: 06-webp-proof
status: pending
depends_on: [02-vocabulary]
requirements: [S4, S6]
touches:
  - contracts/webp-proof.schema.json
  - webp_proof.py
  - test_webp_proof.py
lane: none
agent: codex
gate: python3 -m unittest -v test_webp_proof
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC, e5cdad6d09326b9fc0c644449ca4903cda96fe14, python3 -m unittest -v test_webp_proof, exit 0, 12 tests, 0 skips"
---

# Define the independent embedded metadata verifier

## Change

Define the proof manifest and decision table in S6. Take a private inventory
of each required field and block, including identity, representation,
multiplicity, precision, exclusions and comparison mode. Match the source
hash, final file hash, policy, tool versions and independent reader evidence.
Represent absent, unavailable, unreadable and changed separately. Fail
closed on a missing category. Separate source-record, embedded-data, pixel,
color, privacy and provenance evidence.

Use synthetic proof records now. The actual encoder and independent read-back
belong to 08 and 13. The output can only hold the item or mark it eligible
for review. Never emit a delete operation or publish payload values.

## Done when

A permitted tagged still with complete matching proof passes. Every omitted
check, changed hash, stale preview, duplicate field, unsupported block or
lossy transform holds. A perfect pixel match plus a verified sidecar and
matching title alone still holds.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S4 and S6 evidence

- `git status --short --branch`, `git log -6 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `c346295`.
  There was no work to resume. `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `cat`, `ls`, `head`, `sed`, `wc -l` and `rg` checked the instructions,
  step limits, downstream steps, callers, schema and changes. The prior
  context search returned no match. The existing sidecar check and
  v1 proof format had no decision for embedded WebP preservation.
- `python3 -c` probes confirmed jsonschema 4.26.0, the suite JSON reader
  and its duplicate key error type. The new schema validated. An empty
  proof returned `hold`. Two probes first accepted a changed record hash
  and an integral float size. The preview now pins the record hash.
  The validator requires integer numbers. Both probes then returned
  `hold`. `python3 -m unittest test_webp_proof` ran 10 tests before
  these fixes and 11 after them. Both runs exited 0.
- The unchanged gate `python3 -m unittest -v test_webp_proof` ran once.
  It exited 0 in 2.205 seconds of test time and 3.31 seconds overall.
  All 12 tests ran. No test skipped. The synthetic `tagged_still`
  fixture was eligible for review. Each missing check and each negative
  case gave `hold`. These included matching pixels, a verified sidecar
  and only the title left in the file. Public proofs use bounded codes.
- The initial policy accepts upright, single, unprofiled JPEG or PNG
  stills. It requires full RGBA8 coverage and exact EXIF and XMP payloads
  when present. The host must supply the saved private approval digest
  and fresh source and published file identities. No native peer ran.
  Steps 08 and 13 must verify the producers and actual final bytes.
  The driver owns the broader checks and timing under load.
- `python3 scripts/secret_guard.py --paths contracts/webp-proof.schema.json webp_proof.py test_webp_proof.py`
  and `python3 scripts/secret_guard.py --staged` found no issues or
  unscanned files. `git diff --check` and `git diff --cached --check`
  found no whitespace errors. `git diff --cached --stat` showed the
  three implementation files.
- `git add -- contracts/webp-proof.schema.json webp_proof.py test_webp_proof.py`
  exited 128 because the sandbox mounted the linked Git index read-only.
  The same command outside the sandbox succeeded.
  `git commit -m "Require independent WebP preservation evidence for review eligibility"`
  created `e5cdad6`. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --name-only c346295 HEAD` confirmed the revision, clean
  tree and three implementation paths.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  `git status --short --branch` showed only this step file.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/06-webp-proof.md` and
  `git commit -m "Record WebP proof checks and scope for step 06"`.

## Resume notes

(none)
