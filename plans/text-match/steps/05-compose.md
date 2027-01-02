---
id: 05-compose
status: pending
depends_on: [04-candidates]
touches:
  - bindings.py
  - runtime.py
  - engine.py
  - suite_arguments.py
  - suite_results.py
  - test_engine.py
  - test_suite_arguments.py
  - test_suite_results.py
  - test_suite_workflow.py
  - test_text_bindings.py
lane: none
requirements: [R2, R4]
gate: python3 -m unittest -v test_text_bindings test_engine test_suite_arguments test_suite_results test_suite_workflow
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Bind source proofs and private artifacts

Use the existing compiler. Add the R4 single-source SHA binding only
for the documented producer and consumer. Check consumed path identity,
not just the shape of the digest. Keep mail source IDs separate. Validate
the same rules at execution. Block partial results from satisfying
complete-input dependencies. Test literal names, arrays, failed reads,
a wrong producer, source mutation, forged output and private errors.
Preserve exact legacy checks. Update existing setup only for approved
additions.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
