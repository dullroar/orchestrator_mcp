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
evidence: "2027-01-02 UTC | c0fe289 | python3 -m unittest -v test_image_seeds | exit 0, 4 tests, 0 skips. After the synthetic digest change, python3 -m unittest test_image_seeds ran all 4 with exit 0."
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

### S2, S3, S4 and S6 evidence

- `git status --short --branch`, `git log -5 --oneline`,
  `git log -3 --oneline -- plans/mcp-suite-contracts/steps/08-image-seeds.md`
  and `git rev-parse HEAD` showed a clean branch at `929cc6b` with no
  prior implementation. `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `pwd`, `printenv`, `ls`, `cat`, `head`, `sed` and `rg` checked paths,
  instructions, templates, discovery, proof data, callers and assertions.
  Some searches found no match. `diff -qr` reported three template
  differences. Both targets use R headings. `python3 -c` checked Python
  and the two signatures. It exported each descriptor set and generated
  examples with the parent discovery and proof code.
- Read-only `git -C` checks used `status --short --branch` and
  `rev-parse main` for both clean peers. VIPS was at `8bd825e` and
  metadata at `845d39b`. The runner's `rev-parse HEAD` gave `42b6ecc`.
  The target test used `git archive --format=tar refs/heads/main`
  for each temporary tree. Both `python3 -B scripts/check_plan.py .`
  and `python3 -B scripts/plan_preflight.py plans/suite-contracts-v1`
  exited 0 in each tree. Each preflight reported zero notes.
  `python3 -I "$RALPH_REPO/lib/pick_step.py" ready plans/suite-contracts-v1 --max 2`
  selected only `01-discovery`. Each `python3 -B scripts/build_indexes.py .`
  added the expected plan link. Both test catalogs matched all 32 names.
- Focused `python3 -m unittest` runs selected methods of
  `test_image_seeds.ImageSeeds`. The fixture, plan and mutation checks
  ran first. The target check ran alone, then with plan and mutation
  checks. All exited 0. The unchanged gate ran once in 1.001 seconds
  of test time and 2.39 seconds overall. All four tests ran. Each seed
  rejected eight mutations including missing read-back, pixel-only
  approval, wider grants, weaker assertions and changed gate text.
- `git add -- plans/mcp-suite-contracts/seeds/vips_mcp plans/mcp-suite-contracts/seeds/metadata_mcp test_image_seeds.py`
  first exited 128 because the sandbox mounted the linked index
  read-only. Staging outside the sandbox succeeded.
  `python3 scripts/secret_guard.py --staged` first reported two
  generic-secret findings for the synthetic native token digest.
  Both examples now use a zero placeholder. The parent helper computed
  fresh approval hashes. `python3 -m unittest test_image_seeds` ran all
  four tests in 0.992 seconds with no skips. After staging again the
  scan found no issues and no unscanned files. No exception was added.
- `python3 scripts/build_indexes.py` left parent indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  `git diff --check` and `git diff --cached --check` found no whitespace
  errors. `git diff --stat`, `git diff --name-only` and
  `git diff --cached --stat` checked scope and staging.
  `git commit -m "Seed VIPS and metadata discovery and independent WebP checks"`
  created `c0fe289`. `git diff --name-only 929cc6b HEAD` showed only the
  two seed trees and the test. The worktree was clean.
- The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/08-image-seeds.md` and
  `git commit -m "Record image seed verification for step 08"`.
  The driver owns the broader checks and timing under load. No required
  check skipped. The plans do not prove native preservation. Operator
  dispatch and live verification belong to steps 11 through 13.

## Resume notes

(none)
