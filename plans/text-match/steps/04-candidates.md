---
id: 04-candidates
status: pending
depends_on: [03-policy]
touches:
  - text_candidates.py
  - test_text_candidates.py
lane: none
requirements: [R1, R2, R4]
gate: python3 -m unittest -v test_text_candidates && python3 text_candidates.py --verify
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Verify all child candidates before enabling a route

Use the existing child runner on separately approved checkouts. Record
exact heads, tree IDs, schema digests, pins and checks outside Git.
Require the document reader and export, mail through step 08, the
matcher and the updated archive host. Verify coverage by live qualified
name and expected schema. Refuse stale, missing or unexpected entries.

Build a read-only checker against the private evidence directory and
current discovery. Test both valid receipts and substituted revisions.
Do not require the later mail integration check to start this step.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
