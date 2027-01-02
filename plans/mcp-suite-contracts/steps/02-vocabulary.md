---
id: 02-vocabulary
status: pending
depends_on: [01-catalog]
requirements: [S1, S2, S3, S4]
touches:
  - contracts/v1.schema.json
  - contracts/roles.json
  - suite_contract.py
  - test_suite_contract.py
lane: none
agent: codex
gate: python3 -m unittest -v test_suite_contract
claimed_by: ""
claimed_at: ""
evidence: "2027-01-02 UTC | e64cd1b75370ecb6c185ccc23520ffac957174b5 | python3 -m unittest -v test_suite_contract | exit 0, 14 tests, 0 skips"
---

# Define one vocabulary without losing native meaning

## Change

Use the installed JSON Schema validator. Define request, operation, result
and proof schemas from [S1 through S4](../spec.md). Freeze required fields,
version negotiation, limits and optional extensions. Map every catalog key to
one action, subject, typed roles, option units and output meaning. Specify an
explicit native-only reason when a reversible mapping is unsafe. Retain the
native schema digest. Use the public name at the boundary and one alias table.

Test the native spelling, effect and cardinality for each collision. Cover
cases where a singular field accepts a glob and a plural field resolves
to one input. Do not invent a global input-to-path substitution or a second
policy registry. Keep the definitions local and dependency-free for peers.

## Done when

Validate one positive and one negative example per role and all catalog
entries. Reject duplicate keys and unclassified operations. Ambiguous tasks
need a subject or a question. No bare method chooses a server.

## Record

Record the unchanged gate, result, date and commit in `evidence`. See [the goal](../goal.md) for stop and resume rules.

### S1 to S4 evidence

- `git status --short --branch` and `git log -5 --oneline` showed a clean
  step branch at `25755e9`. There was no earlier work to resume.
  `python3 scripts/plan_preflight.py plans/mcp-suite-contracts` reported
  zero errors and zero notes.
- `cat`, `head`, `ls`, `rg` and `sed` traced the plan, catalog, aliases,
  bindings, host schemas and peer limits. Some searches had no match.
  One search exited 2 because Pandoc has no `docs/tool-reference.md`.
  Its README and server code confirmed the inline, glob and directory rules.
  The v1 glob limit for Pandoc uses the host scan limit of 4096 entries.
  Native clients keep their existing interfaces.
- Read-only `python3 -c` checks reported jsonschema 4.26.0, 126 host
  routes and 137 catalog entries. They listed field types and defaults.
  `Draft202012Validator.check_schema` accepted the schema. The vocabulary
  loaded all 137 entries. `date -u +%F` gave 2027-01-02.
- `python3 -m unittest test_suite_contract` exited 0 with 13 tests and
  again with 14. The gate in `evidence` ran once. It took 0.406 seconds
  in unittest and 1.80 seconds overall. No test skipped. The examples
  cover the four collisions, each role, unit and type errors, duplicate
  keys, native exceptions and the limits of a byte proof.
- `python3 scripts/secret_guard.py --paths contracts/roles.json contracts/v1.schema.json suite_contract.py test_suite_contract.py`
  and `python3 scripts/secret_guard.py --staged` found no issues or
  unscanned files. `git diff --check` and `git diff --cached --check`
  found no whitespace errors. `git diff --cached --stat` listed four files.
- The first `git add -- contracts/roles.json contracts/v1.schema.json suite_contract.py test_suite_contract.py`
  exited 128. The sandbox made the worktree index read-only. The same
  command outside the sandbox succeeded. `git commit -m "Define and validate v1 roles for the 137 qualified MCP operations"`
  created the revision above. `git rev-parse HEAD`, `git status --short --branch`
  and `git diff --name-only 25755e9 HEAD` confirmed the revision, a clean
  tree and only the four declared files.
- `python3 scripts/build_indexes.py` left the indexes unchanged.
  `python3 scripts/check_context.py` reported all five checks OK.
  `git status --short --branch` showed only this step file for evidence.
- The driver owns the next gate run and broader checks. This single run
  gives no timing under concurrent load. Measure that on the driver run.
  Live discovery, argument compilation and result projection belong to
  steps 03 through 05.

## Resume notes

(none)
