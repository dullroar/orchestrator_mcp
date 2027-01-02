# Mailbox requirements for suite-contracts-v1

## Goal and exclusions

Support opt-in discovery and one safe handoff. Keep native validation,
limits and side effects. No policy or storage expansion is in scope.
The source for R1 to R3 is the documented suite contract S1 to S5 and
its fixed examples below. Record target approval and date before execution
where the target requires it.

## Requirements

### R1. Qualified discovery

Use [the request and response](fixtures/discovery.json) and
[the portable helper](fixtures/suite_advertise.py). Return the reviewed
operations for `mbox`. Check live input and output schemas and the
negotiated protocol. Preserve all old calls. Test invalid versions,
stale cursors, name swaps and schema changes in `test_mail.py`.
Never return real roots, file names, private inputs or credentials.

### R2. Mailbox behavior

Use the native tests named in the second gate and `test_mail.py`.
Check these cases against `server.py` and the fixed role map.

- Distinguish a whole review index from one page. For two synthetic
  messages use max_messages=1. Bind the cursor to the same source_id
  and selection. Follow next_cursor to null. Reject a stale source and
  stop on a repeated cursor. Give each CSV page a new output_path.
- Bind `export_eml` to the mailbox source_id and message byte offset.
  Bind `export_attachment` to the inspected EML source_id and part index.
  Reject a wrong identity, a bad offset and an unknown part. Never
  substitute a mailbox identity for an EML identity.
- Keep headers, bodies, addresses, filenames, hashes, offsets and cursors
  private. Test a changed source during export and a publication race.
  Require no partial file, no overwrite and no mail mutation.

### R3. Verified handoff

Use [the fixed consumer example](fixtures/handoff.json) in `test_mail.py`.

Build `box.mbox` with two messages. Run `mbox.export_review_index`
once for the whole source. Require a closed database without WAL,
shared memory or journal sidecars. Inspect the exact file, then compare
the `file_metadata.query_sqlite` request for `path=review.sqlite`.
Run the fixture SELECT on the closed copy in read-only mode. Expect
total=2 and the same count in the producer result. Block the handoff
if a sidecar exists. Keep all rows private.

## Constraints and delegated authority

Use only the step paths and gates. Keep the fixtures fixed. No original
may change. Require a new destination, separate state and both grants
for a workflow. Keep hidden paths, hydration and privilege flags out.
Escalate contradictions, a scope change or a protected check that cannot
run as written. Do not push or change another repository.

## Acceptance and evidence

Protect both step gates, all existing native assertions and the full
level in `test-levels.toml`. The first step lists the only permitted
changes to existing expectations. Record each gate and its result in
the step evidence. Follow [the test schedule](plan.md#test-schedule).

## Exceptions and retirements

None proposed. Record any incorrect test, documentation error or withdrawn
rule separately. A tolerated violation needs an owner decision, rationale,
affected parties, measurement and review date.
