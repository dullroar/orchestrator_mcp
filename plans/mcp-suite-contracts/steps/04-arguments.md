---
id: 04-arguments
status: pending
depends_on: [02-vocabulary]
requirements: [S3, S5]
touches:
  - suite_arguments.py
  - test_suite_arguments.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_arguments
test_level: full
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC, 1dab0451ed476f27ec6d4ad280f3ce10e48f8897, python3 -m unittest -v test_suite_arguments, exit 0, 10 tests, 0 skips"
---

# Map typed roles to the native argument sets

## Change

Build a pure compiler from the role table. Resolve each qualified operation,
then typed source, auxiliary inputs, destination and options. Support exact
file, bounded list, directory, explicit glob, pair, inline and verified
reference variants. Retain original order and duplicates where meaningful.
Use explicit seconds, pixel dimensions, profile and GPX units. Validate
against the peer schema. Test rather than guess defaults.

Reject duplicate option fields, mixed syntax, privileged roots, hidden
controls, hydration, overwrite, option paths that escape and missing roles.
Do not copy approval fields from an unrelated producer. Emit ordinary
arguments for the existing validation path. No peer calls or disk writes.

## Done when

Replay the two equivalent thumbnail calls in S3 and every reversible role
mapping. Reject a video substituted for a still list, an output directory
used as a file, an unapproved token and a raw path where inline input was
required. Native-only operations remain available through native syntax.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S3 and S5 evidence

- `git status --short --branch`, `git log -6 --oneline` and
  `git rev-parse HEAD` showed a clean step branch at `0557ef6`. There
  was no work to resume. `date -u +%F` gave 2027-01-02.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` reported
  zero errors and zero notes.
- `cat`, `ls`, `ls -lh`, `rg` and `sed` traced the instructions, schemas,
  bindings, peers and receipt checks. Some searches found no match.
  The lookup for `suite_vocabulary.py` exited 1. The mailbox and GPX
  searches at the first paths exited 2. The relevant files were
  `suite_contract.py`, `mail_scan.py` and `gpx_tools/paths.py`.
- Read-only `python3 -c` probes loaded 137 descriptors and listed the
  bindings, required fields, types, defaults and native exceptions.
  A synthetic probe showed that `archive.inspect_manifest` could take
  a token reference inside `previous`. The compiler now rejects this.
  `test_archive_approval_binds_selection_and_plan` checks the rejection.
- `python3 -m unittest test_suite_arguments` exited 0 with 6 tests,
  then with 10 tests on each of three runs. The gate in `evidence`
  ran once. It took 0.428 seconds in unittest and 1.40 seconds overall.
  No test skipped. The S3 thumbnail calls gave the same task and
  approval inputs. The catalog test replayed 121 reversible operations
  and the five native-only peer examples. Tests used the catalog and
  synthetic schema constraints. No peer ran.
- `python3 scripts/secret_guard.py --paths suite_arguments.py test_suite_arguments.py`
  and `python3 scripts/secret_guard.py --staged` found no issues or
  unscanned files. `git diff --check` and `git diff --cached --check`
  found no whitespace errors. `git diff --cached --stat` listed two files.
- `git add -- suite_arguments.py test_suite_arguments.py` exited 128.
  The sandbox made the Git index read-only. The same command outside
  the sandbox succeeded. `git commit -m "Compile v1 workflow roles into checked native peer arguments"`
  created the revision in `evidence`. `git rev-parse HEAD`,
  `git status --short --branch` and `git diff --name-only 0557ef6 HEAD`
  confirmed the revision, a clean tree and only the two declared files.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported five checks OK.
  `git status --short --branch` showed only the step file.
  `git add -- plans/mcp-suite-contracts/steps/04-arguments.md` stages
  this record for `git commit -m "Record argument compiler checks for step 04"`.
- Step 07 can call `compile_step(step, schema, producers=earlier_tasks)`
  after parameter expansion. Use the peer input schema and key the
  tasks by ID. Keep the file and result references until execution.
  Step 07 must check receipts and expanded counts. Step 12 owns live
  schema replay. The driver owns broader tests and timing under load.

## Resume notes

(none)
