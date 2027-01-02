---
id: 10-host-seed
status: pending
depends_on: [08-image-seeds, 09-domain-seeds]
requirements: [S1, S2, S3, S4, S5, S6]
touches:
  - plans/mcp-suite-contracts/seeds/archive_mcp/**
  - plans/mcp-suite-contracts/waves/peers.tsv
  - plans/mcp-suite-contracts/tools/check_wave.py
  - test_wave.py
lane: none
agent: codex
gate: python3 -m unittest -v test_wave
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC at 316a9517785efd13c51c5b77fed07d42b58699b2. python3 -m unittest -v test_wave exited 0. Ten tests ran in 14.348 seconds. No skips."
---

# Complete the reviewed registry and wave definition

## Change

Prepare the archive child seed named `suite-contracts-v1`. Include archive
discovery, the explicit policy entries for all proposed additions and the
consumer route checks. Keep the registry in archive. Preserve all old
entries, extraction tokens, grant handling, aliases and private deadlines.
Test the difference between cached routes and explicit recovery flags.
Check shared filesystem rules on all peer fixtures without copying over
platform-specific diagnostics.

Register the three new public read-only discovery routes at 600 seconds.
Preserve existing policies. Include private `gpx.write_kml` with the
same policy and scoped schemas as `write_gpx` (3600 seconds, no retry).
Step 03 of the GPX seed adds the descriptor in `fixtures/write_kml.json`.
Include all four WebP tools in the paired handoff. Use private reads at
1800 seconds and a private preview/apply at 7200 seconds. Require the
exact deadlines in the producers and consumers. Keep the earlier
fixture rosters for the points where each is used.

In the archive seed, test the argument collision between Host.call's
tool selector and the v1 discovery field named tool. Support routing
that field without breaking existing calls. Preserve the existing
conversion_failed rejection on mixed Pandoc text and structured returns.
Provide its bounded native failure payload privately to the caller for
projection without logging it or changing public exceptions or receipts.
Check the Resume notes on 07. Do not retry a batch or write.

Create `waves/peers.tsv` relative to this plan. Use literal tabs and header
`repo, base, child_plan, mode, source, run` in that order. Use the seven
peer repo names from the baseline, main, suite-contracts-v1, seed,
`seeds/<repo>` and yes. Keep the parent out. Use the current runner's
manifest reader and ready checks. Validate all seeds, including the original
step gates and target test levels. Check a mutated seed and duplicate target.

Implement `tools/check_wave.py` to verify the exact fan-out heads and build a
private candidate checkout parent for 12. Read the final plan heads after
`fanout.py verify`. Check each full SHA, status and evidence. Never use a
seed branch as the completed child. Resolve each interpreter explicitly.
Reject stale, dirty or overlapping paths. Never push or provision here.

## Done when

Seven seeds and seven distinct rows pass the runner's read-only checks.
An unclassified route, mismatched target, changed base or altered gate fails
the tests. The harness can stage a synthetic clean head without writing
outside a private temporary area.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S1 through S6 evidence

- `git status --short --branch`, `git log -5 --oneline` and
  `git rev-parse HEAD` showed the clean step branch at `36025d3`.
  No prior work needed a restart. `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `cat`, `ls`, `rg`, `head`, `tail`, `sed` and `wc -c` traced the plan,
  peer code, tests, fixtures and runner. Some searches had no match.
  The tools folder and an optional target template spec were absent.
  No seed had a loop configuration. One invalid `cat -m` option gave
  no data. The descriptor checks used parsed JSON.
  Read-only `python3 -c` and `python3 -B -c` probes checked the environment,
  main refs, schemas, digests, policies and test levels. They also supplied
  the archive examples from the parent exports and producer fixtures.
- `python3 "$RALPH_REPO/lib/fanout.py" ready --plan-dir plans/mcp-suite-contracts --wave peers`
  reported seven ready targets. The first
  `python3 plans/mcp-suite-contracts/tools/check_wave.py ready` exited 1.
  The new checker applied the parallel job restriction to a serial child.
  The runner starts one job per child. Its wave pool runs separate children.
  After the correction, the same command reported seven ready targets.
  All seven main revisions supplied valid test levels and preflight checks.
  No child gate changed.
- `python3 -m unittest test_wave.Contracts test_wave.Local.targets test_wave.Local.mutations`
  ran seven tests. `python3 -m unittest test_wave.Candidate.stage test_wave.Candidate.reject`
  ran two. `python3 -m unittest discover -p test_wave.py -k Contracts`
  ran nine with the local checks from the module loader.
  `python3 -m unittest test_wave.Local.archive_reader test_wave.Candidate.stage test_wave.Candidate.reject`
  ran three after the additional evidence checks. All exited 0.
  `env -u REPOS_ROOT -u RALPH_REPO python3 -m unittest discover -p test_wave.py -v`
  ran five portable tests with exit 0. This simulated hosted discovery.
- The gate in `evidence` ran once. Elapsed time was 15.753 seconds.
  It checked the 126 original policies and eight additions, both extraction
  paths, seven storage implementations, the target readers and changed
  seeds. The real runner verified synthetic evidence for seven temporary
  repositories. The harness staged clean detached plan heads and removed
  the temporary copies. Missing acceptance and stale records failed closed.
  No check skipped. The driver owns the full level and timing under load.
  Step 11 owns real child execution. Step 12 owns live route checks.
- `git status --short --untracked-files=all`, `git ls-files --others --exclude-standard`,
  `git diff --stat`, `git diff --check`, `git diff --cached --stat` and
  `git diff --cached --check` showed only step files and clean whitespace.
  `git add -- plans/mcp-suite-contracts/seeds/archive_mcp plans/mcp-suite-contracts/tools/check_wave.py plans/mcp-suite-contracts/waves/peers.tsv test_wave.py`
  first exited 128 because the sandbox made the Git index read-only.
  The same command outside the sandbox staged 16 files.
  `python3 scripts/secret_guard.py --staged` found no issues or unscanned files.
  `git commit -m "Seed archive discovery and host policies and verify the seven peer candidates"`
  saved `316a951`. The branch was clean.
- `python3 scripts/build_indexes.py` left all indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses `git add -- plans/mcp-suite-contracts/steps/10-host-seed.md`
  and `git commit -m "Record archive seed and peer wave verification for step 10"`.
  Check both commits with `git diff --name-only 36025d3 HEAD`.

## Resume notes

(none)
