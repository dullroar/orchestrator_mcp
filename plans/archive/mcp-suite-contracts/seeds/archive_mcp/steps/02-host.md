---
id: 02-host
status: pending
depends_on: [01-discovery]
touches:
  - tool_policy.py
  - host.py
  - test_tool_policy.py
  - test_suite_host.py
lane: none
requirements: [R2, R3, R4, R5]
gate: .venv/bin/python -m unittest -v test_suite_host test_tool_policy test_host test_handoff test_suite_discovery
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Enforce the reviewed routes

## Change

Implement [R2 through R5](../spec.md). Extend only the explicit entries
in `tool_policy.py`. Leave aliases, private limits, overrides and retry
rules intact. In `test_tool_policy.py` update only the expected counts
for ffmpeg (21), gpx (16), metadata (35), pandoc (4) and vips (33).
Keep archive (17) and mbox (8). Embed the fixed public policy map from
`fixtures/policies.json` in the new tests. Compare every qualified key
and value. Check actual default deadlines at `asyncio.wait_for`.

In `Host.call`, separate the selector from the native `tool` field.
For example, accept a second positional selector and take the old
keyword selector from arguments only when the positional one is absent.
Keep all validation on one path. Test both legacy forms and the filtered
call through the host. Assert the exact arguments received by the session.

For `pandoc_convert`, test the mixed batch in `fixtures/routes.json`
as one text block and as a structured `result`. Preserve the exception
type, code and public representation. Make the original text or object
available on that rejection only, for example as `exc.private_result`.
Omit it if JSON encoding fails or exceeds 16 MiB. Never truncate it.
Do not keep shared failure state. Check a subsequent call, a malformed
return, an oversized return and a transport failure. Test that the batch
runs once and produces no output receipt or public payload.

## Done when

Use the new tests for the routes, extraction grants and all cases in
[R5](../spec.md#r5-consumer-routes). Embed the required synthetic examples
in the tests. Follow [the WebP handoff](../handoff.md) exactly.
Test both old and new peers. Compare advertised, enabled, registered
and client-bound names. An unknown client view stays unknown.
Test a missing peer, same-count swap, changed output schema, wrong
protocol and unclassified write. Keep unrelated routes available.
Keep the originals, ledger and private state separate. No sibling
checkout or active server is required.

## Record

Record the gate, result, revision, date and skips in evidence.
Keep the gate, scope, seed fixtures and existing assertions intact.

## Resume notes

(none)
