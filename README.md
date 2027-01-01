# orchestrator_mcp

Run local workflows across seven independent MCP servers. The orchestrator
is a stdio server for clients and a client of the seven peers. Each peer
still accepts direct calls. No network service is required.

| Server | Tools | Role |
| --- | ---: | --- |
| [archive](https://github.com/dullroar/archive_mcp) | 17 | Archives, ZIP extraction and verification |
| [ffmpeg](https://github.com/dullroar/ffmpeg_mcp) | 20 | Audio and video |
| [file_metadata](https://github.com/dullroar/metadata_mcp) | 29 | File inspection, metadata and SQLite |
| [gpx](https://github.com/dullroar/gpx_mcp) | 14 | Tracks, routes and waypoints |
| [mbox](https://github.com/dullroar/mbox_mcp) | 8 | Mailboxes, attachments and review indexes |
| [pandoc](https://github.com/dullroar/pandoc_mcp) | 3 | Document conversion |
| [vips](https://github.com/dullroar/vips_mcp) | 32 | Image processing |

The [shared registry](https://github.com/dullroar/archive_mcp/blob/main/tool_policy.py)
defines 123 policies. A live server must also advertise the operation.
New names stay disabled until reviewed. A missing peer does not disable
workflows that use other servers.

## Install

Use Python 3.12 through 3.14. Clone this repository and
[archive_mcp](https://github.com/dullroar/archive_mcp) as siblings.
Archive supplies the host, policy registry, local path checks and transport.
Use archive revision `b02e31894d275f761e89f9ec30e341dacae6ea86` or a compatible successor.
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
  Directory queries use the peer's own scan rules. A directory scan is not
  a frozen inventory. Use an exact manifest for decisions about individual files.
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
The smoke test exercises all eleven tools against a real archive server.
Use `python smoke.py --fleet` to check all seven local peers, including
document, image and metadata handoffs. Tests use temporary synthetic files.

## License

[MIT](LICENSE)
