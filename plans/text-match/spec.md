# Passage matching and orchestration

**Proposed.** The archive brief asks for reusable, deterministic passage
matching across publications and reply chains. These names, limits and
thresholds are implementation proposals. Approve them before building
the peer. They are distinct from the document equivalence rules.

## R1. A discoverable peer

Create `text_match_mcp` with native stdio, the current shared filesystem
policy, strict schemas, independent installation and synthetic tests.
Implement the current suite discovery contract from `mcp-suite-contracts`.
Use `text_match` in clients, policy and workflows. Expose these operations.

| Tool | Intended request | Effect and policy |
| --- | --- | --- |
| `list_roots` | Discover granted local directories | Private read, 600 s |
| `capabilities` | List roles, options, limits, profile revisions and availability | Read, 600 s |
| `compare_passages(path_a, path_b)` | Find repeated or edited spans in two UTF-8 texts | Private read, 600 s |
| `match_passage_bundle(path)` | Match quoted passages across a verified selection | Private read, 600 s |

Both match tools accept optional `limit` (1–100, default 20) and an opaque
`cursor`. Continue with the same inputs. Include a compact count by match
kind and next cursor. Keep a single normal page below 32 KiB.

Name the intent, input kind, coverage limits and next action in native
descriptions. Publish the v1 actions `compare` and subjects `text.passage`
and `text.passage_bundle`. Declare exact paths, no globs. Use the current
suite vocabulary for paired inputs. Teach discovery when to call a reader,
how to distinguish complete from partial evidence and when to stop.
Accept no arbitrary commands, regex programs, model names, URLs or inline
mail. Cache no bodies. Require no runtime downloads.

**Check.** In a fresh client, use only tool discovery and example inputs
to choose the right route for every question in [the plan](./plan.md).
Test native and hosted calls separately. Capture the qualified operations
chosen, round trips and response sizes. No script, body paste, manual
file loop or repository lookup may be needed. A missing operation must
produce an actionable status. Keep normal discovery under 4 KiB per page
and page the rest with a contract-bound cursor.

## R2. Inputs and evidence

For two texts, apply the exact shared `semantically_stripped_v1` rules
from the pinned [document profiles](https://github.com/dullroar/pandoc_mcp/pull/28).
Keep independent whole-text digests for comparison. For
`passage_bundle_v1` validate the [mail handoff](https://github.com/dullroar/mbox_mcp/pull/7)
before matching. One bundle defines its own dictionary. Equal IDs across
bundles mean nothing. Never request or reconstruct the original words.

Require the schema version, profile ID, Unicode version, source identity,
message ordinals and digests, explicit header edges, ordered parts,
alternative groups, region roles, quote depth and positive integer token
arrays. Use zero-based half-open ranges within a region. Reject duplicate
keys, unknown fields, invalid references, negative counts and ambiguous
ordinals. Limit either route to 16 MiB total input and 100,000 tokens.
Allow 2–64 messages in a bundle. Reject an unsupported profile or Unicode
version. A changed bundle invalidates all cursors. An incomplete part must
remain visible as missing evidence.

**Check.** Use a private result with summary counts, method and profile
versions, coverage, warnings, suppression counts and at most 100 range
pairs per page. Bind continuation to both inputs and settings. For each
pair give both source ordinals, part and region IDs, ranges, matched length,
edit positions, roles and ambiguity. Return no words, snippets, token IDs,
headers, paths or embedded content. No text-bearing errors. Empty inputs,
invalid coverage or resource exhaustion cannot become `no_match`.

## R3. Ordered matches and edits

1. Use [NLTK ngrams](https://www.nltk.org/api/nltk.util.html#nltk.util.ngrams)
   to index consecutive runs of eight stripped words within a region.
   Compare different items only. Verify all eight IDs, then extend left
   and right while IDs agree. Never bridge part or region boundaries.
   Merge overlapping seeds on the same diagonal. Count each span once.
2. Return maximal exact spans of at least 12 words. Retain shorter spans
   only as weak clues inside a declared reply. Mark repeated signatures,
   attribution, boilerplate, low diversity and competing sources. Exclude
   known signature regions from positive evidence. Cap a seed at 64
   occurrences per region and total candidate pairs at 50,000. Report
   suppression. Never hide a missing result behind a zero count.
3. Align gaps and flanks of up to 256 words per side near verified anchors
   with [NLTK edit alignment](https://www.nltk.org/api/nltk.metrics.distance.html#nltk.metrics.distance.edit_distance_align).
   Give each distinct local token one temporary code point shared by that
   pair. Keep the mapping in memory. Report insertions, deletions and
   substitutions separately. Verify the edit path reconstructs the target.
   Do not label a changed span exact. Cap total alignment work at two
   million matrix cells. Mark longer or excessive gaps unresolved.
4. Sort deterministically by source, part, region and start on both sides.
   Preserve ties. Group equivalent alternatives for counts and retain
   every witness. Separate declared reply links from textual overlap.
   An unlinked forward stays unlinked. Unmatched words can predate the
   known messages. Do not infer authorship or suppress an occurrence.

A synthetic NLTK 3.10.4 trial used `Take the narrow trail over the ridge and meet at the bridge before sunset`.
Adding `Agreed` at the start and changing `before` to `after` retained
five shared eight-word windows. Require the exact run `[0,12)` against
`[1,13)`, one insertion at target 0 and one substitution at source 12.
Require zero false parents on the five-client chain. Test a changed digit,
nested quotes, a repeated slogan, reordered blocks, a footer, empty text
and a short reply. Include punctuation-sensitive evidence for numbers
where available. Never turn a passage match into a whole-file decision.

**Check.** Pin the tested dependency after checking support on the suite's
Python versions. Compare with `difflib.SequenceMatcher(autojunk=False)`
on the same fixtures. Record peak memory, time, missed spans and false
positives. Keep the profile and ranges stable across platforms. No trained
model, language data or stemmer is needed. Report undercoverage for
languages without whitespace word breaks.

## R4. Policy, data flow and proof

Keep `archive_mcp/tool_policy.py` authoritative. Add R1 policies and
the following reviewed private routes. Preserve all existing policies.

| Operation | Effect | Host deadline |
| --- | --- | --- |
| `pandoc.fingerprint_document_text` | Read | 3,600 s |
| `pandoc.export_document_text` | Write | 3,600 s |
| `mbox.export_passage_bundle` | Write | 3,600 s |

Keep `mbox.inspect_eml` and `mbox.export_review_index` private. Review
their changed schemas, including opt-in text fields. Verify the command
mapping in `archive_mcp/verify_registry.py` and the host response logic
in `host.py`. A structured Pandoc result must not pass through the legacy
string success check. Configure `ORCHESTRATOR_TEXT_MATCH_PYTHON` under
the trusted sibling path. Never allow arguments to choose an interpreter.

Use existing path roles and receipts. For `expected_source_sha256` add
one scoped binding from a successful single-item document fingerprint
to its matching source only. Reject a batch, mismatch, unverified file,
unrelated step or user-selected result field. Keep `source_id` distinct
from a digest. Recheck the source inside the producer. A partial result
can inform review but cannot satisfy a dependency that needs complete text.
Respect one input root per step. No automatic retries for writes.

**Check.** Require exact qualified sets across eight peers and their
coordinator, including no missing or unclassified tools. Reconcile
contract revisions, private flags, timeouts, aliases and schema digests.
Compare legacy and v1 workflows. Test unavailable peers, stale tools,
tampered inputs, receipt substitution, output collisions, cancellations,
resumption and private-result retrieval. Require [both recipes](./workflows.md)
to pass over real stdio. Normal status and saved templates must contain
no personal data. Treat local job state and derivatives as private.
