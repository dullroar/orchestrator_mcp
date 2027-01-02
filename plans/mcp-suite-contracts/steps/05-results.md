---
id: 05-results
status: pending
depends_on: [02-vocabulary]
requirements: [S4, S5]
touches:
  - suite_results.py
  - test_suite_results.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_results
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Keep errors and evidence when projecting native results

## Change

Implement the S4 projection as a pure function. Retain native status and
proof scope. Map known codes to bounded common categories. Distinguish
transport failure, rejected input, unavailable backend, partial success,
stale approval, conflict and verification failure. Do not parse a command,
an arbitrary file reference or an untrusted next operation from free text.

Use synthetic returns for mailbox cursors, Pandoc partial lines, GPX per-file
errors, an image review with `gif_inspection_only`, and a metadata record
that proves bytes only. Test an archive page with no more records and a
video probe without a duration. Preserve null, false and zero separately.

## Done when

Each fixture retains item order and native evidence. Unknown results and
looping cursors fail closed. Public summaries contain no raw metadata,
coordinates, mail, preview tokens or paths. A failed row has no verified
artifact. A partial response cannot silently become a complete one.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

## Resume notes

(none)
