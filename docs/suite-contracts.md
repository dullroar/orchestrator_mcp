# Suite contracts

Use native calls with each peer. The orchestrator also accepts a v1
`request` in a workflow step. It compiles the request to native arguments
before approval. Keep the public server ID and exact tool name together.
Use `file_metadata` for the repository `metadata_mcp`. The host uses
`metadata` internally.

## Discover a route

1. Refresh `tools/list` on each server. Check the input schema for
   `capabilities`. When it accepts v1, send this object to that tool.

```json
{"contract_version":1,"limit":20}
```

2. Use the same query with `cursor` set to `next_cursor` until it is null.
   To select one tool, start a new query with `tool`. Stop on a repeated
   or stale cursor. Restart discovery after a change. On an older server
   use only the advertised native arguments. The four original
   `capabilities` tools still accept an empty object.
3. Compare the subject, input kind, number of inputs, units and approval
   rule. Ask which source the user means if two choices fit. Check
   `list_roots` on each peer. Use the native format probe for codec support.
   `unknown` gives no assurance that the encoder works.
4. Call `orchestrator.discover_servers`. Compare the qualified names with
   the client list. Call `orchestrator.describe_tool` for each selected pair.
   Check both schemas, digest and host policy. Stop on a mismatch.
   The coordinator's own `capabilities` describes only its own tools.

## Migration table

Use exactly one of `arguments` and `request` per step. Each v1 request
has `contract_version` 1. Bind roles in `inputs` and `outputs`. Keep native
option names in `options`. Each row below has an example in both forms.

| Server and tool | Native fields | v1 roles and options |
| --- | --- | --- |
| `archive.inspect_archive` | `item` | `source` with ID and path |
| `ffmpeg.create_contact_sheet` | `input`, `output` | One video path and a PNG destination |
| `vips.create_contact_sheet` | `input_paths`, `output_file` | A list of still paths and a destination. Use `order: given` to keep the order. |
| `ffmpeg.generate_thumbnail` | `input`, `output`, `timestamp_seconds` | Video to frame. Specify numeric seconds. |
| `vips.thumbnail` | `input_path`, `output_file`, `width` | Still to image. Specify pixels. |
| `file_metadata.export_metadata_csv` | `directory`, `destination`, `preview` | Directory to CSV. Review the private preview before apply. |
| `mbox.export_metadata_csv` | `path`, `output_path`, `max_messages` | Mailbox to CSV. Use a new file for each page. |
| `mbox.inspect_mbox` | `path`, `max_messages`, `cursor` | Keep the source and page size. Bind the prior result. |
| `file_metadata.inspect_file` | `path` | One source path. This starts the WebP review. |
| `gpx.inspect_gpx` | `paths` | A list of source paths |
| `pandoc.pandoc_convert` | `source`, `source_is_file`, `output_file`, `to` | Use a path for a file. For inline input use `text` and specify `source_format`. |
| `orchestrator.validate_workflow` | Steps with `arguments` | Same workflow with `request` on mapped steps |

Use the operation's `native_only` reason and the examples in
[roles.json](../contracts/roles.json) for exceptions. Keep coordinator
calls outside the step list. A workflow cannot set root grants, overwrite
files or request hydration.

## Run the examples

Send either object to `orchestrator.validate_workflow`. This checks the
workflow against live peers without running a step. The first object
uses native arguments. The second makes the same calls with roles.

```json
{"workflow":{"steps":[
  {"id":"zip","server":"archive","tool":"inspect_archive","arguments":{"item":{"id":"trip","path":"track.zip"}}},
  {"id":"track","server":"gpx","tool":"inspect_gpx","arguments":{"paths":["track.gpx"]}},
  {"id":"page","server":"pandoc","tool":"pandoc_convert","arguments":{"source":"note.md","source_is_file":true,"to":"html5","output_file":"note.html"}},
  {"id":"stills","server":"vips","tool":"create_contact_sheet","arguments":{"input_paths":["images/b.png","images/a.png"],"output_file":"grid.png","order":"given"}},
  {"id":"video","server":"ffmpeg","tool":"create_contact_sheet","arguments":{"input":"clip.mp4","output":"frames.png","rows":2,"columns":2}},
  {"id":"thumb","server":"vips","tool":"thumbnail","arguments":{"input_path":"images/a.png","output_file":"thumb.png","width":2}},
  {"id":"frame","server":"ffmpeg","tool":"generate_thumbnail","arguments":{"input":"clip.mp4","output":"frame.jpg","timestamp_seconds":2}},
  {"id":"directory","server":"file_metadata","tool":"export_metadata_csv","arguments":{"directory":"images","destination":"files.csv","preview":true}},
  {"id":"mail","server":"mbox","tool":"export_metadata_csv","arguments":{"path":"box.mbox","output_path":"headers.csv","max_messages":1}},
  {"id":"first","server":"mbox","tool":"inspect_mbox","arguments":{"path":"box.mbox","max_messages":1}},
  {"id":"second","server":"mbox","tool":"inspect_mbox","arguments":{"path":"box.mbox","max_messages":1,"cursor":{"$result":"first"}}},
  {"id":"webp","server":"file_metadata","tool":"inspect_file","arguments":{"path":"images/a.png"}}
]}}
```

```json
{"workflow":{"steps":[
  {"id":"zip","server":"archive","tool":"inspect_archive","request":{"contract_version":1,"inputs":{"source":{"id":"trip","path":"track.zip"}}}},
  {"id":"track","server":"gpx","tool":"inspect_gpx","request":{"contract_version":1,"inputs":{"source":[{"path":"track.gpx"}]}}},
  {"id":"page","server":"pandoc","tool":"pandoc_convert","request":{"contract_version":1,"inputs":{"source":{"path":"note.md"}},"outputs":{"destination":{"path":"note.html"}},"options":{"to":"html5"}}},
  {"id":"stills","server":"vips","tool":"create_contact_sheet","request":{"contract_version":1,"inputs":{"source":[{"path":"images/b.png"},{"path":"images/a.png"}]},"outputs":{"destination":{"path":"grid.png"}},"options":{"order":"given"}}},
  {"id":"video","server":"ffmpeg","tool":"create_contact_sheet","request":{"contract_version":1,"inputs":{"source":{"path":"clip.mp4"}},"outputs":{"destination":{"path":"frames.png"}},"options":{"rows":2,"columns":2}}},
  {"id":"thumb","server":"vips","tool":"thumbnail","request":{"contract_version":1,"inputs":{"source":{"path":"images/a.png"}},"outputs":{"destination":{"path":"thumb.png"}},"options":{"width":2}}},
  {"id":"frame","server":"ffmpeg","tool":"generate_thumbnail","request":{"contract_version":1,"inputs":{"source":{"path":"clip.mp4"}},"outputs":{"destination":{"path":"frame.jpg"}},"options":{"timestamp_seconds":2}}},
  {"id":"directory","server":"file_metadata","tool":"export_metadata_csv","request":{"contract_version":1,"inputs":{"source":{"directory":"images"}},"outputs":{"destination":{"path":"files.csv"}},"options":{"preview":true}}},
  {"id":"mail","server":"mbox","tool":"export_metadata_csv","request":{"contract_version":1,"inputs":{"source":{"path":"box.mbox"}},"outputs":{"destination":{"path":"headers.csv"}},"options":{"max_messages":1}}},
  {"id":"first","server":"mbox","tool":"inspect_mbox","request":{"contract_version":1,"inputs":{"source":{"path":"box.mbox"}},"options":{"max_messages":1}}},
  {"id":"second","server":"mbox","tool":"inspect_mbox","request":{"contract_version":1,"inputs":{"source":{"path":"box.mbox"}},"options":{"max_messages":1,"cursor":{"$result":"first"}}}},
  {"id":"webp","server":"file_metadata","tool":"inspect_file","request":{"contract_version":1,"inputs":{"source":{"path":"images/a.png"}}}}
]}}
```

Use synthetic inputs for a trial. Supply a ZIP that contains the track,
a GPX file, a Markdown file, two PNGs, a three-second video and a mailbox
with two messages. For a different mailbox, request the second page only
if the first result has a cursor. Keep the source, private state and output
directories separate. Pass the workflow and absolute source and output roots
to `plan_workflow`. Review the steps, grants and destinations before
`run_workflow`. See the [approval sequence](../README.md#a-video-frame-and-its-dimensions).

Set `contract_version` to 1 in `workflow_status` for a v1 view. Use
`result_step` for one private result. Check status, warnings, items,
remaining pages and proofs. A partial batch cannot supply a verified file.
Bind a verified output by step ID and relative path with `$file`. Use
`$result` only for a matching producer and selection. Check both grants.
Never retry an uncertain write.

## WebP review

Keep the original. A pixel check or a sidecar alone means `hold`.
After file inspection, inventory the source with
`file_metadata.inventory_webp_source`. Verify the private record.
Stage a new file with `vips.convert_image` in `lossless_checked` mode.
Review the private `file_metadata.transfer_webp_metadata` preview.
Bind the transfer to that approval. Reopen the final bytes with
`vips.verify_webp_pixels` and `file_metadata.verify_webp_metadata`.
Check the original again. Only complete, current evidence for all seven
scopes can give `eligible_for_review`. Neither decision permits removal
or replacement. Keep unsupported layouts and GPS preservation on hold.

## Release checks

Use the [installation settings](../README.md#install). Use a Python
environment with both the orchestrator and archive requirements. Set
each peer interpreter explicitly. Install the native backends. Keep
the baseline commits in each local Git history.

The optional seed tests in `python -m unittest -v` check the peer
catalogs before implementation. To replay them after cleanup, use separate
local checkouts with `main` at each peer revision in
[baseline.json](../contracts/baseline.json). Set `REPOS_ROOT` to their
parent, `RALPH_REPO` to the runner and `RALPH_WORK` to a new empty directory
outside the checkouts. Keep `ORCHESTRATOR_REPOS` pointed at the installed
peers. This test setup reads the old catalogs and tests the current host.
It does not require the old rollout branches or change the recorded evidence.

For the original wave set `REPOS_ROOT` to the checkout parent,
`RALPH_REPO` to the runner and `RALPH_WORK` to the private wave directory.
Run `python3 suite_live.py acceptance --wave peers`.
This checks the child evidence and runs both live checks and the examples.
Never substitute release copies for failed wave evidence.

For release, use the revisions in `records/acceptance.md` under
`plans/mcp-suite-contracts` or `plans/archive/mcp-suite-contracts`.
Compare each tested PR tree with the squash tree. Account for the plan
archive separately when comparing the wave candidate. Set
`ORCHESTRATOR_REPOS` to the absolute parent of seven clean checkouts
at the published commits. Run the complete matrix with the last command.
The first two commands isolate failures.

```sh
python3 suite_live.py verify --wave published
python3 suite_webp.py verify --wave published
python3 suite_live.py acceptance --wave published
```

Stop on a mismatch, missing prerequisite, skip or failure. Require the
full parent checks and hosted jobs on the exact PR head. A pin change
requires fresh CI. Deploy readers first. Enable v1 requests only after
the fleet and clients agree. Keep native syntax until a separate review.

## Rollback

1. Stop new requests. Keep jobs, receipts and originals. Wait for active
   writes to stop. Inspect any uncertain write before further action.
2. Disable v1 in clients. Restore the prior coordinator, archive registry
   and peers together from the `revisions` map in
   [baseline.json](../contracts/baseline.json) in clean separate checkouts.
   Restore the matching interpreter settings and checkout parent.
3. Restart peers and the coordinator. Refresh client discovery. Compare
   all 126 original peer routes and eleven workflow tools. Run the prior
   native smoke checks before reopening access. Replan stale jobs only
   after review. Never reuse an approval with a different interpretation.
