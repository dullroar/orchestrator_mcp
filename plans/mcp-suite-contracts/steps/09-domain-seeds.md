---
id: 09-domain-seeds
status: pending
depends_on: [05b-result-coverage, 07-compose]
requirements: [S1, S2, S3, S4, S5]
touches:
  - plans/mcp-suite-contracts/seeds/ffmpeg_mcp/**
  - plans/mcp-suite-contracts/seeds/gpx_mcp/**
  - plans/mcp-suite-contracts/seeds/mbox_mcp/**
  - plans/mcp-suite-contracts/seeds/pandoc_mcp/**
  - test_domain_seeds.py
lane: none
agent: codex
gate: python3 -m unittest -v test_domain_seeds
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC, 5e1a5edd622152aaf8532e95b0c75d31ad0bc133, python3 -m unittest -v test_domain_seeds, exit 0, 10 tests, 0 skips."
---

# Prepare four domain plans for discovery and handoffs

## Change

Write `suite-contracts-v1` seeds for the four listed targets. Use the
target's plan template and tests in each case. Include the common discovery
request, local contracts, old clients and one real cross-server example.
Keep each plan independently testable against fixed consumer fixtures.

- FFmpeg must distinguish profiles, sample times, streams and contact sheets.
  Test a missing encoder and a thumbnail passed to VIPS.
- GPX must report resolved input counts, track versus route, units, location
  sensitivity and the single GPX or KML constraint on `write_gpx`.
- Mbox must distinguish an index from a page and bind message, part, cursor
  and source identity. Check a closed review database with file metadata.
- Pandoc must preserve inline versus path input, standalone document
  attributes and individual batch failures. Hand off exact files only.

Keep the role mapping, roster and focused gates in each seed. Protect native
assertions, no-overwrite defaults, side effects and redaction. Validate with
the targets' own parsers in isolated copies. Do not provision any child.

## Done when

Four distinct seeds have a ready step and pass target preflight. Tests catch
a dropped domain constraint, stale tool alias, broken path handoff and a
failed batch item reported as success.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### Worker checks on 2027-01-02 UTC

- `git status --short --branch`, `git log -6 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `929cc6b`.
  There was no work to resume. `date -u +%F` gave 2027-01-02.
  `printenv REPOS_ROOT RALPH_WORK` confirmed the local setup.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `cat`, `head`, `ls`, `sed`, `rg` and `rg --files` traced the plan,
  role and result readers, target templates, native test names, Docker
  copies and test levels. Searches for existing local test loaders and
  a GPX parity count found none. The search for four `check_plan.py`
  files exited 2. Mailbox uses the pinned plan controls through
  `check_context.py`. The other three targets have standalone readers.
- `python3 -c` probes checked discovery signatures and role mappings,
  compiled four exact producer and consumer pairs, and projected the
  mixed Pandoc result. The fixture export used those parent functions.
  The direct alias rejection probe exited 1 with `invalid_step` as
  expected. Temporary index probes showed that root lookup reached
  an ancestor of the disposable copy.
- `python3 -m unittest test_domain_seeds` first reported four failures
  and one error. Each copy now has its own root marker and all three
  index headers. The public schema now checks the alias before the
  test catalog lookup. Two subsequent runs completed all ten tests.
  `env -u REPOS_ROOT python3 -m unittest discover -p test_domain_seeds.py -v`
  ran all six portable tests. This simulated hosted discovery without
  sibling checkouts. The named gate requires all four target readers.
- `python3 -m unittest -v test_domain_seeds` ran once. Exit 0, ten tests
  in 1.010 seconds, 2.15 seconds overall, no skips. Each isolated copy
  ran its own index builder, plan checks and
  `python3 scripts/plan_preflight.py plans/suite-contracts-v1`.
  Each plan has one ready step. Each preflight reported zero errors
  and zero notes. The tests rejected missing domain rules, stale tool
  and server names, a wrong file and a failed item marked successful.
- `git status --short --untracked-files=all`, `git diff --stat`,
  `git diff --check`, `git diff --cached --stat` and
  `git diff --cached --check` showed only the four seeds and their
  test before the implementation commit. No whitespace errors.
  `git add -- test_domain_seeds.py plans/mcp-suite-contracts/seeds/ffmpeg_mcp plans/mcp-suite-contracts/seeds/gpx_mcp plans/mcp-suite-contracts/seeds/mbox_mcp plans/mcp-suite-contracts/seeds/pandoc_mcp`
  exited 128 on the read-only linked index. The same command outside
  the sandbox succeeded. `python3 scripts/secret_guard.py --staged`
  found no issues or unscanned files.
- `git commit -m "Seed discovery and verified handoffs for FFmpeg, GPX, mailbox and Pandoc"`
  created `5e1a5ed`. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --dirstat=files,0 929cc6b HEAD` confirmed the revision,
  clean tree and seed directories.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/09-domain-seeds.md` and
  `git commit -m "Record step 09 domain seed verification"`.
- No child was provisioned. The driver owns broader suites and timing
  under load. Fixed contracts cannot prove live compatibility. Run the
  child gates and full levels on their candidates, then replay the
  live handoffs in step 12.

## Resume notes

(none)
