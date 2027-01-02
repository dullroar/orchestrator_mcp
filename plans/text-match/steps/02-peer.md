---
id: 02-peer
status: pending
depends_on: [01-contract]
touches:
  - plans/text-match/seeds/text_match_mcp/**
  - test_text_match_seed.py
lane: none
requirements: [R1, R2, R3]
gate: python3 -m unittest -v test_text_match_seed
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Prepare the independent text matcher

Prepare a child plan for a new `text_match_mcp` checkout using the
current repository template. Follow the suite's child-plan mechanism.
Require the shared filesystem policy, exact document profile revision
and step 01 artifacts. Do not build NLP into the coordinator.

Give the child separate gates for the pure matching module, scoped MCP
tools and private failures, discovery, real stdio and both OS builds.
Require the R3 edit script and baseline comparison. Validate the child
plan against its intended template. No runtime registration in this step.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
