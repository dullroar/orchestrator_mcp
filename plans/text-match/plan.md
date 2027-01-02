---
gist: "Read me when: introducing the text_match peer, matching drafts or following quotes across mail clients."
---

# A ninth server for matching passages

**Proposed.** Add `text_match_mcp` as an independent stdio peer named
`text_match`. Give agents two operations, `compare_passages` for text files
and `match_passage_bundle` for private selections. Keep NLTK behind those
operations. The question is which words survived and where they changed.

## Choose the shortest route

| Agent intent | Route |
| --- | --- |
| Do these DOCX and PDF files have the same words? | One `pandoc.fingerprint_document_text` call with two paths |
| Is a whole mail body also a document? | Compare that profile with `mbox.inspect_eml` or the private review index |
| Which paragraphs did the publisher change? | Use the [draft comparison](./workflows.md#two-editions) |
| Which messages quote this passage? | Use the [reply workflow](./workflows.md#quoted-replies) |
| Are these two UTF-8 texts partly the same? | Call `text_match.compare_passages` directly |

The [document plan](https://github.com/dullroar/pandoc_mcp/pull/28)
owns readers and the versioned profiles. The
[mail plan](https://github.com/dullroar/mbox_mcp/pull/7) owns MIME,
quote regions and thread structure. The matcher works on text or local
word IDs. The orchestrator owns composition. The archive host still
owns the only policy registry. See the [contract](./spec.md).

This boundary keeps large bodies local. It also lets another agent
compare transcripts, revisions or quoted articles without mail software.
A new peer adds a process and a contract to maintain. The two independent
inputs justify that cost. Avoid a separate service call per email.

## Steps

| Step | Result | Prerequisite |
| --- | --- | --- |
| [01](./steps/01-contract.md) | Freeze shapes, review signals and both example workflows. | Approved contract |
| [02](./steps/02-peer.md) | Prepare the independent peer implementation plan and fixtures. | 01 |
| [03](./steps/03-policy.md) | Prepare the matching archive policy change. | 02 |
| [04](./steps/04-candidates.md) | Verify the actual peer, document, mail and host candidates. | 03 and named upstream work |
| [05](./steps/05-compose.md) | Bind verified files and exact source digests. | 04 |
| [06](./steps/06-discovery.md) | Make discovery and templates sufficient for a new agent. | 05 |
| [07](./steps/07-fleet.md) | Test the entire route and publish operating guidance. | 06 |

## Execution and parallelism

This plan follows `mcp-suite-contracts`. Check its current contracts and
approved peer revisions before implementation. Do not change that plan's
eight-server baseline or take over a running checkout. Register the new
peer against the resulting suite. Use a separate worktree per repository.

Run parent steps in order. The matcher can start after the document
profile module is available. Mail step 08 consumes step 01 here. Use mail
through step 08 for step 04 here. Run mail step 09 after composition works.
This avoids waiting for one another's final integration tests.

Follow the existing parent and child plan convention. Create the new
repository from the reviewed template only during approved implementation.
No child writes through the parent checkout. Keep receipts outside Git.
Each child has its own branch, tests and review. Recheck the reviewed
tree after a squash merge. Pin the revisions used for the full run.

## Test schedule

Run `python3 scripts/plan_preflight.py plans/text-match` before execution.
Use each focused gate. Steps 01, 05, 06 and 07 change fixtures, bindings
or test infrastructure and owe full validation. Run `test-levels.toml`
full, root unit tests, ordinary smoke and `python smoke.py --fleet`.
Require the context job and both hosted OS jobs on the exact candidate.
Keep the old positive and negative routes. A missing peer or skipped
integration check leaves that route unverified.

## Recovery

Enable new routes after readers and policies agree. Refresh both direct
and host discovery after jobs stop. If parity fails, keep affected routes
disabled, retain private receipts and restore the last compatible set.
A stale job needs a new plan. Do not retry a write of unknown outcome.
