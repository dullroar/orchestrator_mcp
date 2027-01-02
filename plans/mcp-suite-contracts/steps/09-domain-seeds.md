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
evidence: ""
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

## Resume notes

(none)
