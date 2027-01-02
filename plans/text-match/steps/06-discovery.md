---
id: 06-discovery
status: pending
depends_on: [05-compose]
touches:
  - contracts/roles.json
  - suite_catalog.py
  - suite_discovery.py
  - suite_advertise.py
  - suite_contract.py
  - test_suite_catalog.py
  - test_suite_contract.py
  - test_suite_discovery.py
  - test_suite_selection.py
  - test_result_coverage.py
  - test_text_discovery.py
  - examples/text-match/**
lane: none
requirements: [R1, R4]
gate: python3 -m unittest -v test_text_discovery test_suite_catalog test_suite_contract test_suite_discovery test_suite_selection test_result_coverage
claimed_by: ""
claimed_at: ""
evidence: ""
---

# Make common tasks discoverable without a script

Publish the new reviewed roles and both templates in the current suite
format. Preserve the historical baseline. Test exact deltas, version and
availability reporting, stale cursors and recovery. Use a clean client
and the intent table to test route selection using descriptions alone.
Require parameter substitution and native and common requests to choose
equivalent policies. Verify status payloads contain only bounded counts.
Leave all operation permissions with the host.

## Record

Record the command, revision, date and result above. Keep the gate intact.
If interrupted, record the remaining work below.

## Resume notes

None.
