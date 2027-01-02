# Evidence from the independent reviews

These are observations at the start of the plan. Refresh them before changing
a contract. Use public server IDs in workflows. The seven peer totals exclude
the workflow server itself.

| Public ID | Repo and reviewed change | Peer tools | Distinctions to keep |
| --- | --- | ---: | --- |
| archive | [archive_mcp #26](https://github.com/dullroar/archive_mcp/pull/26) | 17 | Item IDs, selection, roots, tokens and ledger. Recovery flags apply to the explicit extraction sequence. |
| ffmpeg | [ffmpeg_mcp #30](https://github.com/dullroar/ffmpeg_mcp/pull/30) | 20 | Stream index, profile, numeric seconds and native encoder availability |
| file_metadata | [metadata_mcp #36](https://github.com/dullroar/metadata_mcp/pull/36) | 32 | Canonical fields, per-field status, preview tokens and private records. Host key `metadata`. |
| gpx | [gpx_mcp #22](https://github.com/dullroar/gpx_mcp/pull/22) | 14 | Object kind and units. `write_gpx` needs one resolved input. Summary bounds can reveal locations. |
| mbox | [mbox_mcp #6](https://github.com/dullroar/mbox_mcp/pull/6) | 8 | Source identity, message and part indexes, cursor and private fields |
| pandoc | [pandoc_mcp #27](https://github.com/dullroar/pandoc_mcp/pull/27) | 3 | Inline or path source, string results, per-item errors, standalone metadata |
| vips | [vips_mcp #44](https://github.com/dullroar/vips_mcp/pull/44) | 32 | Pixel geometry, orientation, color policy, page selection and frame limits |
| orchestrator | [orchestrator_mcp #2](https://github.com/dullroar/orchestrator_mcp/pull/2) | separate | Eleven workflow tools. A host receipt verifies recorded bytes. Inspect domain results separately. |

## What drift looked like

The direct client exposed 117 qualified peer names. Fresh peers exposed 126.
An older running host enabled 123. The new archive registry and fresh
orchestrator agreed on all 126. The same metadata version appeared with
different tool lists. A restart changed the facts available to the caller.
Record the client view only when supplied. A peer cannot infer it.

Compare [the registry](https://github.com/dullroar/archive_mcp/blob/71280ab917a5de7d5d024c3a3b3ad1dc79f025b0/tool_policy.py),
[the compiler](../../../bindings.py), [discovery](../../../server.py) and
[the live smoke](../../../smoke.py). The original `123` assertion failed on
an updated host. A new `record` input also needed a binding to pass a verified
sidecar to its reader. Both faults show why name counts alone are insufficient.

## Cases the vocabulary must distinguish

| Native calls | What an agent can share | What changes the call |
| --- | --- | --- |
| `vips.create_contact_sheet` and `ffmpeg.create_contact_sheet` | Make a contact sheet | Ordered `input_paths` to `output_file` versus one video `input` to `output` |
| `mbox.export_metadata_csv` and `file_metadata.export_metadata_csv` | Export tabular metadata | Mailbox `path`, cursor and new `output_path` per page versus `directory`, fields, preview and `destination` |
| `vips.thumbnail` and `ffmpeg.generate_thumbnail` | Produce a preview image | Still width and crop versus video stream and timestamp |
| `probe`, `get_info`, `inspect_file`, `inspect_gpx`, `inspect_eml`, `inspect_archive` | Inspect before a decision | Streams, headers, file facts, geometry, message parts and archive members prove different things |
| Seven `list_roots` calls, four `capabilities` calls and four format lists | Discover grants or native support | Report operation-specific availability and root scope separately. Compare each producer with its consumer. |

The shared path policy had three source variants. Archive adds drive
diagnostics and metadata has selection helpers. Preserve the common denials
and the extra diagnostics. Test the behavior before sharing code.
