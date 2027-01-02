# Suite contract v1

This is the proposed interface. Today's callable interfaces are in
[the baseline](baseline.md) and each live schema. The words **must** and
**reject** below define acceptance tests.

## S1. Identity and coverage

Key every operation by public server ID and exact tool name. Treat
`metadata_mcp` as the repository and `metadata` as the archive host's internal
alias for `file_metadata`. Never dispatch a bare method found by search.
Compare the complete sets of advertised, registered, enabled and client-bound
names. Report an unavailable client view as unknown. Test a same-count swap,
a stale schema under an unchanged version, a disabled peer and a new tool.
Keep unrelated routes available. An extra name needs an explicit reviewed
policy for effect, privacy, retry and deadline in the archive host.

Start from 126 peer operations and eleven workflow tools. Preserve each.
Compare qualified sets against the reviewed change list after additions.
A proposal to add discovery methods can change totals only when both ends
of the new route are tested. Keep coordinator methods out of the peer registry.

### Reviewed GPX addition

On 2027-01-02 the operator requested `gpx.write_kml` and round-trip
tests. Use the same single-source and new-file rules as `write_gpx`.
Preserve waypoint and line geometry with optional elevations. Report
lost times, descriptions and grouping. Check the live private write
route and a verified return to GPX. Keep the existing KML import.

## S2. Common discovery

Use `tools/list` to find `capabilities` and check its input schema. On each
of the eight servers support the same opt-in request. Keep today's four
no-argument responses compatible, including the keys used in host preflight.
Keep the specific format probes for native codec and format evidence.
A legacy server gets only calls supported by its live schema.

```json
{"contract_version":1,"tool":"create_contact_sheet","limit":20}
```

Omit `tool` to list operations on the selected server. Use a bounded page,
stable order and an opaque `cursor` tied to the server, query and contract.
Reject an expired cursor. The response below shows the common fields for
one representative entry. The actual schema digest comes from discovery.

```json
{
  "contract_version": 1,
  "server": "vips",
  "status": "ok",
  "operations": [{
    "tool": "create_contact_sheet",
    "action": "compose",
    "subject": "image.contact_sheet",
    "inputs": [{"role":"source","field":"input_paths","kind":"file","many":true,"glob":false}],
    "outputs": [{"role":"destination","field":"output_file","kind":"file"}],
    "effect": "write",
    "approval": "none",
    "availability": "unknown",
    "details": {"order":"path","accepted_order":["path","given"]}
  }],
  "next_cursor": null,
  "warnings": []
}
```

Every entry must also carry its real schema digest, limits, approval and
proof requirements, sensitivity and native probe reference where applicable.
Distinguish `available`, `unavailable` and `unknown` with a reason. A native
approval of `none` never bypasses workflow approval. Peer self-description
cannot grant permission. Never include actual roots, file names, payloads,
token values or personal metadata in discovery. Use `list_roots` separately.

## S3. Vocabulary and native arguments

Give each tool an action, subject and roles. Use actions such as `discover`,
`inspect`, `validate`, `compare`, `convert`, `compose`, `export` and `verify`.
A subject distinguishes a video frame from an image page. An action describes
intent. It never determines effect or retry policy. Declare named options and
units in the native schema. Unknown options and duplicate roles fail closed.

For opt-in workflow steps, accept exactly one of native `arguments` or a v1
`request`. Keep the tool and server explicit. A request carries typed role
bindings and domain options. The agent can discover these without guessing
which spelling means a file. For example, the following two steps must
compile to the same native call and approval inputs.

```json
[
  {"id":"preview","server":"ffmpeg","tool":"generate_thumbnail",
   "request":{"contract_version":1,"inputs":{"source":{"path":"clip.mp4"}},
              "outputs":{"destination":{"path":"frame.jpg"}},"options":{"timestamp_seconds":2}}},
  {"id":"preview","server":"ffmpeg","tool":"generate_thumbnail",
   "arguments":{"input":"clip.mp4","output":"frame.jpg","timestamp_seconds":2}}
]
```

These are alternatives, never two steps with the same ID in one job.

| Role or concept | Spelling to recognize | Required distinction |
| --- | --- | --- |
| One source | `input`, `input_path`, `path`, `source` | File, inline text, directory, message, item with ID or verified reference |
| Many sources | `paths`, `input_paths`, `items`, `pairs` | Ordered list, explicit pair, wildcard or directory scan, maximum resolved count |
| Secondary input | `donor`, `record`, `overlay_path`, `subtitles` | Bind the specific role and verify the producing step and file |
| Destination | `output`, `output_path`, `output_file`, `destination`, `output_directory` | File, new directory, existing directory or inline return |
| Publication | `dry_run`, `preview`, `expected_preview`, `token`, `plan_id` | No write, preview with token, explicit apply or direct write |
| Continuation | `cursor`, `offset`, `start`, `after`, `start_index` | Cursor type, query identity, next field and terminal condition |

Map by operation and role, never global string substitution. Literal paths
and text remain distinct. Validate nested paths and option-based inputs.
Require explicit units for time, coordinates, elevation, distance and pixels.
Never synthesize defaults that change native output. Carry domain-only tools
through native arguments until a reversible mapping exists. Catalog every
exception with an example and a reason.

## S4. Results, failures and proofs

Keep native results intact. Offer a v1 projection with `server`, `tool`,
`status`, `items`, `artifacts`, `warnings`, `errors`, `next_cursor`, `proofs`
and `details`. Status is one of `ok`, `preview`, `partial`, `error` or
`cancelled`. An unknown shape is an error. Preserve per-item IDs, input order,
native codes, units, evidence limits and retry restrictions. Keep sensitive
results in the private store. A public summary may contain counts and bounded
codes. A receipt with verified bytes cannot turn a partial domain result into
success. Track incomplete pagination separately from failure.

Test text and structured returns, transport errors, a failed native result
inside a successful transport, mixed Pandoc batch lines, an empty page,
a repeated cursor and an oversized private result. No unchecked text can
supply a path, command or next tool. A failed item cannot become a verified
input. Do not automatically retry previews or writes.

## S5. Safe composition

Compile and validate before approval. Bind the native call, versioned mapping,
schema digest, registry policy, selected inputs and output scope to the job.
Recheck at run, resume and verification. Accept old approved jobs only with
the same interpretation. Reject stale mappings and changed files. Keep
single-root steps, disjoint state, source and output trees, immutable
originals and no overwrite. Check both grants before a handoff. Require
explicit file references backed by receipts and typed result references
with matching producer and consumer. Keep hidden, hydration and privileged
options outside workflow requests. Do not widen scan or link behavior.

## S6. WebP replacement blocker

Current `vips.convert_image` with `lossless_checked` strips embedded tags.
`profile="preserve"` is a color policy. A source record proves only its
documented scope. `file_metadata.copy_metadata` can write selected descriptive
XMP fields to WebP. None of those checks proves embedded preservation.

1. Inventory the exact original, size and digest. Read canonical fields and
   raw block coverage before conversion. Build a private, policy-bound
   manifest of required embedded information. Include capture time with
   fractions and offset, orientation, camera, rights, keywords, GPS when
   present, EXIF, XMP, IPTC, ICC, thumbnails and unknown or repeated blocks.
   Classify each as absent, supported or blocking. A failed read is unknown.
2. Start with a declared subset of upright, single, unprofiled stills.
   Reject unsupported layouts, multiple frames, unknown payloads, motion
   data, conflicting tags and unrepresentable required blocks. Keep the
   existing pixel-only mode unchanged. Require an explicit private preview
   before copying sensitive fields. An approved redaction creates a derivative.
3. Stage a new candidate. Transfer supported embedded data with a typed,
   preview-bound operation. Check exact block bytes where promised. For
   documented remaps compare typed values, namespaces, precision, units,
   order and multiplicity. Preserve opaque data exactly or block. Disclose
   every omission. Reject unexpected or synthesized tags.
4. Reopen the **final** WebP independently of the writer. Check structure,
   full decoded dimensions, all RGBA samples including transparent pixels,
   orientation, color and embedded metadata against the pinned source.
   Verify the source is unchanged. Bind both hashes, evidence coverage,
   policy revision and reader versions. Recheck the published bytes.
5. Report pixel, embedded, source-record and policy checks separately.
   A missing, stale, unverifiable or mismatched required check means
   `hold`. A sidecar cannot fill a missing embedded field. Only full proof
   can yield `eligible_for_review`. Never authorize removal or replacement.

## Acceptance

| ID | Positive case | Required rejection or counterexample |
| --- | --- | --- |
| S1 | Compare all direct schemas, approved routes, client view when available and orchestrator tools | Equal-count swap, changed schema at same version, offline peer, unclassified write |
| S2 | Same request and envelope on eight servers, all pages, old clients still pass | Unsupported version, stale cursor, untested encoder, private path leak |
| S3 | Replay native and v1 examples for every peer and every mapped role | Ambiguous bare name, mixed syntax, inline text as a path, invalid unit, duplicate option |
| S4 | Preserve ordered items, native warnings and proof levels | Partial batch, cursor loop, error text, missing field, unverified output |
| S5 | Verify each multi-peer route and one restart with immutable receipts | Wrong token, changed bytes, disallowed root, unverified dependency, uncertain write |
| S6 | Real tagged still survives approved embedding, read-back and full pixel comparison | Pixel-only success, sidecar only, changed timestamp, lost GPS, duplicate XMP, ICC, ancillary data, animation and post-write tampering |

For each row store the synthetic fixture ID, qualified calls, exact revisions,
gate and outcome. Stop release on any missing required result. Measure agent
usability with fixed prompts for the collisions, the two thumbnail operations,
a directory export, a paged mailbox and the WebP decision. Record the first
route and argument validation, extra discovery calls and unsafe choices
before and after. Require correct first routes and valid inputs on all
unambiguous cases, a clarification on ambiguous ones and zero unsafe choices.
Keep evaluation local. No provider submission is needed.
