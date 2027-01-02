# orchestrator_mcp

Run local workflows across seven independent MCP servers. The orchestrator
is a stdio server for clients and a client of the seven peers. Each peer
still accepts direct calls. No network service is required.

| Server | Tools | Role |
| --- | ---: | --- |
| [archive](https://github.com/dullroar/archive_mcp) | 17 | Archives, ZIP extraction and verification |
| [ffmpeg](https://github.com/dullroar/ffmpeg_mcp) | 21 | Audio and video |
| [file_metadata](https://github.com/dullroar/metadata_mcp) | 35 | File inspection, private metadata records and SQLite |
| [gpx](https://github.com/dullroar/gpx_mcp) | 16 | Tracks, routes and waypoints |
| [mbox](https://github.com/dullroar/mbox_mcp) | 8 | Mailboxes, attachments and review indexes |
| [pandoc](https://github.com/dullroar/pandoc_mcp) | 4 | Document conversion |
| [vips](https://github.com/dullroar/vips_mcp) | 33 | Image processing |

The [shared registry](https://github.com/dullroar/archive_mcp/blob/main/tool_policy.py)
defines 134 policies for the v1 fleet. Each key includes the server
and the tool. The eleven workflow tools and coordinator discovery are
separate. A missing peer does not disable workflows that use other servers.

See [Suite contracts](docs/suite-contracts.md) for the native and v1
examples, compatibility checks and rollback. Keep native calls for older peers.

Call `discover_servers` after setup or an upgrade. Compare `available`
(live names), `registered` (reviewed policies) and `enabled` (their
intersection). `in_sync` requires the exact same names on the same peers.
Check each peer's `error`, `server_missing` and `unclassified` before using
`describe_tool`. A match does not guarantee codec support or access to a file.

On Windows a status poll can briefly hold a file open. With the current
Archive host, the coordinator and host retry only the local state file
rename. They wait up to 315 ms in total. Persistent errors stop the update.
They never repeat a tool call to resolve a file sharing error.

The host loads the archive registry at startup and launches peers for
discovery. After a registry update, restart the orchestrator when jobs
have stopped. Restart changed direct servers and refresh the client's
tool list separately. If a tool is still unclassified, review its policy in
`archive_mcp/tool_policy.py` before enabling it. A version or total alone
can hide a stale process.

## Install

Use Python 3.12 through 3.14. Clone this repository and
[archive_mcp](https://github.com/dullroar/archive_mcp) as siblings.
Archive supplies the host, policy registry, local path checks and transport.
The original registry at `71280ab917a5de7d5d024c3a3b3ad1dc79f025b0`
has 126 routes. For all v1 routes use the [reviewed fleet](docs/suite-contracts.md#release-checks).
Install each required peer in its own checkout with its native dependencies.

```sh
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
codex mcp add orchestrator -- "$PWD/.venv/bin/python" "$PWD/server.py"
```

On Windows, use PowerShell from this directory.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
codex mcp add orchestrator -- "$PWD\.venv\Scripts\python.exe" "$PWD\server.py"
```

For other clients, register the same absolute interpreter and script as
a local stdio command. Leave all seven direct entries in place. Refresh
tool discovery after registration or an upgrade.

- `ORCHESTRATOR_REPOS` selects the trusted absolute parent of the checkouts.
  It defaults to this repository's parent.
- `ORCHESTRATOR_<SERVER>_PYTHON` selects an absolute peer interpreter.
  The default is the peer's `.venv`. Use `METADATA` for `file_metadata`.
  For example, set `ORCHESTRATOR_FFMPEG_PYTHON` for a different media environment.
- `ORCHESTRATOR_STATE` selects a private, local state directory. It defaults
  to `MCP-Workflows` in the user home. Keep it separate from the repositories,
  input directories and derivative directories. Keep its parent private.
  State includes arguments, results, file paths and receipts. It is unencrypted.

The host selects call deadlines from 10 minutes to 24 hours. Peer limits
and client timeouts still apply. Allow time for startup, hashing and
verification. Run and resume return a job ID while the steps execute.
Keep the server open. Check progress with `workflow_status`.

## Tools

| Tool | Operation |
| --- | --- |
| `cancel_workflow` | Request a stop at a step boundary. |
| `capabilities` | List v1 descriptors for the coordinator. |
| `describe_tool` | Inspect a live schema, contract digest and policy. |
| `discover_servers` | Compare live names and revisions with the registry. |
| `list_workflows` | List saved definitions or read a selected one. |
| `plan_workflow` | Check permissions, contracts, dependencies and inputs. Issue a job ID and review token. |
| `resume_workflow` | Reuse verified steps after cancellation or interruption. |
| `run_workflow` | Start an approved plan. |
| `save_workflow` | Validate and store a reusable template by content ID. |
| `validate_workflow` | Check the graph and schemas without running steps. |
| `verify_workflow` | Recheck the fleet, source files, result records and output bytes. |
| `workflow_status` | Report state and step errors. Request one private result by step ID. |

## A video frame and its dimensions

First call `discover_servers` and check the three tools with `describe_tool`.
Pass this object as `workflow` to `validate_workflow`. Then call
`plan_workflow` with the same object and two existing, disjoint absolute
directories in `source_root` and `output_root`.

```json
{
  "steps": [
    {"id": "probe", "server": "ffmpeg", "tool": "probe",
     "arguments": {"input": "sample.mp4"}},
    {"id": "frame", "server": "ffmpeg", "tool": "generate_thumbnail",
     "depends": ["probe"],
     "arguments": {"input": "sample.mp4", "timestamp_seconds": 2, "output": "frame.jpg"}},
    {"id": "dimensions", "server": "vips", "tool": "get_info",
     "arguments": {"input_path": {"$file": "frame", "path": "frame.jpg"}}}
  ]
}
```

Review the arguments, steps and destination. Send the returned `job_id`
and `token` to `run_workflow` only after approval. A token binds a plan to its
inputs and settings. It cannot authenticate a person. Poll `workflow_status`
with `job_id`. Set `result_step` to `dimensions` to see the verified result.
Use `verify_workflow` with the same job ID for an independent readback.

## Verify a private metadata record

For a workflow that already produced `small.png` in step `small`, append
these steps. Check the format and the scope of the private record before
approving the job. The record can contain sensitive data.

```json
[
  {"id":"review_record","server":"file_metadata","tool":"preserve_metadata",
   "arguments":{"source":{"$file":"small","path":"small.png"},"destination":"small.metadata.json"}},
  {"id":"save_record","server":"file_metadata","tool":"preserve_metadata",
   "arguments":{"source":{"$file":"small","path":"small.png"},"destination":"small.metadata.json",
                "preview":false,"expected_preview":{"$result":"review_record"}}},
  {"id":"verify_record","server":"file_metadata","tool":"verify_metadata_record",
   "arguments":{"source":{"$file":"small","path":"small.png"},
                "record":{"$file":"save_record","path":"small.metadata.json"}}}
]
```

Both inputs to the last step come from verified job files. For an existing
source and record under the source root, use two relative paths instead.
Read the private result with `workflow_status` and check `verified`, coverage,
exclusions and source identity. This checks the record against that PNG.
It cannot prove that a conversion retained the original's embedded tags.
Keep the original. A pixel check and a sidecar alone give a WebP decision
of [hold](docs/suite-contracts.md#webp-review).

## Workflow rules

- List 1–500 steps in dependency order. Each step names a registered server
  and tool. The host controls commands, environments and roots. It validates
  arguments against the installed schema and rechecks them at execution.
- Use relative paths with forward slashes. Use `.` for an existing working
  directory. Each job has its own new folder under the output root.
  A step reads either the source tree or named verified files from earlier
  steps. Keep all files for a step under one input root. Use the direct peer
  for privileged path options, hydration, overwrite or interactive review.
- `{"$file":"step","path":"name.ext"}` binds a verified job file.
  `{"$result":"step"}` supplies a matching token, plan ID, cursor, source ID,
  inventory digest or page offset. Both forms add a dependency.
  Use explicit `depends` for order alone. Tool data never selects a command.
- Use `{"$param":"movie"}` as an argument value for a template.
  Pass sample `parameters` to `save_workflow` with a name and workflow.
  Pass the returned `workflow_id` and actual `parameters` to plan the next job.
- Keep the source tree stable. Exact inputs and expanded files are hashed.
  Native directory queries use the peer's scan rules. A supported v1
  directory request also pins the selected files and checks for changes.
  Use an exact manifest for decisions about individual files.
- Only reviewed reads allow `retries` (zero through two). A failed step blocks
  its dependents. Cancellation waits for the current step. An interrupted write
  without a verified receipt requires inspection and a new plan.
  Never infer that an output is safe from its name alone.
- Verification checks the recorded files and their hashes. Inspect the
  peer's result for warnings, partial batches, unsupported formats and
  remaining pages. For large results the server returns a private file path.
  Keep job directories private and free from concurrent writers.

## Verification

Run the [template gate](AGENTS.md#local-and-hosted-verification), then use
the orchestrator environment for `python -m unittest -v` and `python smoke.py`.
The restart test uses the configured Archive interpreter or its sibling
`.venv`. The hosted job installs both projects in one environment.
Leave `REPOS_ROOT` and `RALPH_REPO` unset for the ordinary product suite.
These runner settings enable the [original seed checks](docs/suite-contracts.md#release-checks).
The unit tests route every reviewed pair through simulated peer sessions.
The smoke test exercises discovery and all eleven workflow tools against a real archive server.
Use `python smoke.py --fleet` with seven stable checkouts to check exact
tool names and run real document, image, suffix and private record handoffs.
The test uses temporary synthetic files. It fails if a peer changes during
the job. The hosted workflow tests the pinned registry and archive server.

## License

[MIT](LICENSE)
