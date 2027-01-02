# Proposed workflows

These examples describe planned tools. They are acceptance inputs for
implementation. They cannot run on the current eight servers.

## Two editions

For a whole-body answer call `pandoc.fingerprint_document_text` with
`{"paths":["draft.md","print.pdf"]}`. Check the text and stripped match
flags separately. Stop on partial extraction. If the words differ, use
[the draft workflow](./draft-workflow.json) to locate changed passages.

The workflow binds each one-file result to its own source. The compiler
needs a new, narrow `expected_source_sha256` binding for this case.
Export `text_v1` into two new private files. Both inputs to the matcher
come from the same verified job. Where existing UTF-8 texts suffice,
`text_match.compare_passages` accepts `{"path_a":"a.txt","path_b":"b.txt"}`
directly. No conversion or intermediate file is needed for that case.

## Quoted replies

Save [the reply workflow](./reply-workflow.json) with sample parameter
`{"seeds":[0]}` for a synthetic mailbox whose first envelope starts at 0.
Use verified offsets from the same mailbox for an actual selection.
Add a forward as a seed if it lacks thread headers. Inspection supplies
the mailbox change detector. The mail tool rechecks it and resolves the
selection. The peer reads only the verified bundle. Resolve the returned
ordinals with the private mail receipt. Never group unrelated messages
by a common footer or treat an absent parent as an empty reply.

## Verify both examples

1. Use `discover_servers`, `describe_tool` and the common capability
   descriptions. Check actual versions and private policies. Check
   `list_roots` separately. Keep sources, outputs and state disjoint.
2. Use `validate_workflow`, `save_workflow` and `list_workflows`. Call
   `plan_workflow` with the saved ID and parameters. Review the exact
   inputs, limits, writes and destination before `run_workflow`.
3. Poll `workflow_status`. Request only the needed private step. Verify
   coverage, suppression counts and ranges. Run `verify_workflow`.
4. Repeat with `cancel_workflow` and `resume_workflow`. Reuse only verified
   steps. A changed source, part selection, profile, binary, policy,
   schema, result or job artifact must invalidate the corresponding proof.
