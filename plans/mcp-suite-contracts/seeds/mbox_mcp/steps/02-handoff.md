---
id: 02-handoff
status: pending
depends_on: [01-discovery]
touches:
  - test_mail.py
lane: none
requirements: [R2, R3]
gate: .venv/bin/python -m unittest -v test_mail.SuiteHandoffTests test_mail.MailTests.test_page_and_resume test_mail.MailTests.test_eml_attachment test_mail.MailTests.test_source_change_during_export_discards_staged_file test_mail.MailTests.test_no_overwrite_including_publish_race test_mail.MailTests.test_index_is_global_private_and_uses_explicit_rules_before_the_catch_all
test_level: full
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Check mailbox pages and review indexes

## Change

Implement all [R2 and R3 cases](../spec.md#requirements) in
`test_mail.py` under `SuiteHandoffTests`. Add tests only. Keep the discovery tests.
Use the existing synthetic setup and native calls. Copy the fixed
`fixtures/handoff.json` values into the test. Compare the producer
arguments with the role mapping. Run the producer on a private source
and check its result and the actual derivative independently.

Use the fixed consumer as a test double. Bind the exact `$file` path
and producer ID to a receipt for the final size and digest. Compare
the qualified consumer and its native arguments with the fixture.
Require a single input root and both grants. Check rejection before
any consumer call for a stale digest, missing receipt, changed path,
wrong producer, failed item, partial result or denied grant. Never
derive a path from returned text. Keep the host logic out of production.

## Do not change

Keep the gate, fixtures, native assertions, filesystem policy, error
codes and redaction. Do not edit files outside the listed scope.

## Already done by earlier steps

01-discovery supplies the reviewed roster and the portable helper.

## Done when

The domain cases and exact handoff pass with no peer installed.
Check that failure leaves the source unchanged and sends no consumer
call. Keep raw results, paths and diagnostic text private. Retain only
counts and bounded codes in public evidence.

## Record

Record the revision, date, gate, result and skips in evidence. If work
remains, record the cause and next check below.

## Resume notes

(none)
