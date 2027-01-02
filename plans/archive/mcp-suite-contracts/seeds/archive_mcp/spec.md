# Archive requirements for suite-contracts-v1

## R1. Archive discovery

Keep all 17 archive tools. Extend only `capabilities`. Compare
[the fixed example](fixtures/discovery.json) and the full roster with
actual stdio responses. Preserve the old response for calls without
discovery fields, including scoped calls. Keep `inputs`, limits, formats,
aliases, roots and handoffs for legacy clients. Do not put any real root,
path, token or private value in v1. Keep the separate native format probe.

## R2. Extraction and grants

- Check `routes` and `selected` on both paths. For
  `cache_extraction_plan`, follow each cursor until null. Bind
  `run_extraction_job` to the same items, roots, flags, selection,
  plan_id and approved token. Check apply, progress, resume and verify.
  Reject both recovery flags on these cached calls.
- For `plan_extraction`, `extract` and `verify_extraction`, keep the same
  selection, roots and flags. Require the preview token on both consumers.
  Test `recover_album_spaces` and `recover_album_periods` separately.
  Reject both together, wrong IDs, changed flags and stale tokens.
  Check the ledger, original bytes and no overwrite.
- Hand a verified extracted GPX to `gpx.validate_gpx` only after a
  matching hash and both grants. Require disjoint state, input and
  output trees. Reject links, hidden files, hydration, privileged writes,
  network drives and traversal. Keep the platform drive diagnostics.

## R3. Host policy

Keep all 126 policies. Use public `file_metadata` and internal `metadata`.
Add exactly these qualified entries. Only reads can retry.

| Public operation | Effect | Private | Seconds |
| --- | --- | --- | --- |
| ffmpeg.capabilities | read | no | 600 |
| gpx.capabilities | read | no | 600 |
| pandoc.capabilities | read | no | 600 |
| gpx.write_kml | write | yes | 3600 |
| vips.verify_webp_pixels | read | yes | 1800 |
| file_metadata.inventory_webp_source | read | yes | 1800 |
| file_metadata.verify_webp_metadata | read | yes | 1800 |
| file_metadata.transfer_webp_metadata | preview | yes | 7200 |

Check each producer descriptor and consumer deadline against the same
policy. The transfer can write on apply. Both phases use the preview
policy. Keep the old VIPS discovery deadline. Never infer policy from
a description. Deny an unclassified operation before dispatch.

## R4. Calls and private failures

Use [the schema pairs and native examples](fixtures/routes.json).
Route `Host.call('archive', 'capabilities', contract_version=1, tool='extract')`
without a selector collision. Preserve positional and keyword selectors.
Check policy, both live schemas and the protocol. Reject invalid arguments
before calling a session. Never use a filter as the dispatch target.

Preserve `Rejected('conversion_failed')` for mixed Pandoc text and
structured returns. Give only the immediate caller the bounded native
failure for private projection. Preserve item order. Never log the payload
or put it in exception arguments, diagnostics or receipts. No automatic
retry, successful receipt, file binding or handoff can follow the failure.

## R5. Consumer routes

Replay the four fixed handoffs with synthetic sessions. Check the exact
consumer fields, file reference, hash, grants and schema digest. Require
a closed mailbox index. Test missing receipts, partial results, changed
bytes, wrong aliases and denied grants. Use the same scoped input and
output schemas for `gpx.write_kml` and `gpx.write_gpx`. Require a verified
new KML file before the return to GPX. Keep loss warnings private.

Use [the paired WebP contract](handoff.md) for the four new image calls.
Test the exact input fields, scoped pair reads, stage, preview, apply and
both independent final reads. Reject missing approval, stale hashes,
a changed reader, a second root or an existing destination. Check the
private examples and the public evidence shape. Only the parent decides
eligibility. Never authorize replacement or removal.
