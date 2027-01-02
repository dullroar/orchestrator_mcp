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
evidence: "2027-01-02 UTC at 018d6f77532f127aae9aeb4788e62e1bcb3d59a8. python3 -m unittest -v test_suite_results ran 16 tests with exit 0 and no skips. See S4 and S5 evidence."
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

### S4 and S5 evidence

- `git status --short --branch` and `git log -5 --oneline` showed a clean
  branch at `c346295`. No previous work needed a restart. `date -u +%F`
  gave 2027-01-02. `python3 scripts/plan_preflight.py plans/mcp-suite-contracts`
  reported zero errors and zero notes.
- `cat`, `ls`, `head`, `sed`, `rg` and `wc -l` checked the plan, schema,
  callers, test owners, peer return shapes and file sizes. Some searches
  found no match. One pattern had a quote error. Two peers define errors
  outside `errors.py`. The corrected searches found the actual definitions.
  Read-only `python3 -c` checks read the schema, catalog and `Host.call`.
  One catalog query raised `KeyError` for a missing `required` key.
  The corrected query confirmed that some peers omit output schemas.
- `python3 -c` probes checked mixed Pandoc lines and an empty mailbox.
  Four malformed returns first reported success. A near-limit error
  raised `contract_limit`. Regression tests now cover all five cases.
  `python3 -m unittest test_suite_results` ran 13, 16 and 16 tests.
  Each run exited 0. The unchanged gate ran once. It took 0.390 seconds
  of test time and 1.47 seconds overall. No test skipped.
- The synthetic fixtures check private native data, public counts and
  codes, page order, cursor loops and limited proof. The caller must
  supply the cursor history and bind artifacts to checked receipts.
  Unknown shapes return an error. The caller keeps the original when
  the private result exceeds the state limit.
- `python3 scripts/secret_guard.py --paths suite_results.py test_suite_results.py`
  and `python3 scripts/secret_guard.py --staged` reported zero findings
  and zero unscanned files. `git diff --stat`, `git diff --check`,
  `git diff --cached --stat` and `git diff --cached --check` confirmed
  the scope and found no whitespace errors.
- `git add -- suite_results.py test_suite_results.py` exited 128 because
  the sandbox mounted the linked index read-only. The same command
  outside the sandbox exited 0.
  `git commit -m "Project native MCP results with private evidence and bounded public summaries"`
  created `018d6f7`. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --name-only c346295 HEAD` confirmed a clean tree and
  the two implementation files.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  Only this step file changed for evidence. The evidence commit uses
  `git add -- plans/mcp-suite-contracts/steps/05-results.md` and
  `git commit -m "Record result projection checks for step 05"`.
- The driver owns the full suite and timing under load. This unit gate
  does not test live transport or restart. `Host.call` can reject mixed
  Pandoc lines before the engine stores them. Step 07 must account for
  that boundary when it connects the projection. Step 12 checks live
  returns against the candidate peers.

## Resume notes

(none)
