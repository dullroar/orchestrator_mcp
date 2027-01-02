---
gist: "Read me when: you need common discovery, arguments, results and verified handoffs across the eight MCP servers."
---

# A common language for the MCP suite

## Approach

Start with the two tools named `create_contact_sheet`. One takes a list of
stills. The other samples a video. An agent needs the subject and the shape
of the input before the name is useful. Give it that information at discovery
time and keep both tools. Apply the same test to every operation.

Use the existing MCP schemas, the archive host's policy registry and the
orchestrator's compiler. Keep native calls available. Add a versioned view
of common roles and a small, opt-in workflow syntax. The host compiles it
to a reviewed native call before approval. Producers keep their codecs,
units, limits and private evidence. See [the contract and examples](spec.md)
and [the observed differences](baseline.md).

This is a parent plan in `orchestrator_mcp`. The templates in this repo and
`repo-template` match. Use the current
[Ralph fan-out tool](https://github.com/dullroar/ralph-looper/blob/main/docs/fanout.md)
for the seven peers. The archived `sharpen-mcp-suite` plan shows the earlier
pattern. Its launcher is historical.

## Steps

| Step | Observable change | Depends on |
| --- | --- | --- |
| [01](steps/01-catalog.md) | Reproducible catalog of qualified operations and differences | none |
| [02](steps/02-vocabulary.md) | Validate roles, schemas, examples and compatibility rules | 01 |
| [03](steps/03-discovery.md) | Serve and consume the shared discovery view | 02 |
| [04](steps/04-arguments.md) | Compile common input and output roles into native arguments | 02 |
| [05](steps/05-results.md) | Normalize success, partial results, errors and private evidence | 02 |
| [05b](steps/05b-result-coverage.md) | Check every baseline native result, including negative cases | 05 |
| [06](steps/06-webp-proof.md) | Define independent WebP preservation checks and negative fixtures | 02 |
| [07](steps/07-compose.md) | Connect the compiler, receipts and resume path | 03, 04, 05 |
| [07b](steps/07b-selection.md) | Bind v1 directory inputs and reject unsafe scans | 07 |
| [08](steps/08-image-seeds.md) | Prepare the paired VIPS and file metadata plans | 05b, 06, 07 |
| [09](steps/09-domain-seeds.md) | Prepare FFmpeg, GPX, mailbox and Pandoc plans | 05b, 07 |
| [10](steps/10-host-seed.md) | Prepare the archive host plan and validate the seven targets | 08, 09 |
| [11](steps/11-verify-children.md) | Operator runs the children and verifies the exact candidates | 07b, 10 |
| [12](steps/12-live-contracts.md) | Exercise direct and orchestrated calls against those candidates | 11 |
| [13](steps/13-webp-roundtrip.md) | Prove preservation and refusal on real synthetic conversions | 12 |
| [14](steps/14-release-checks.md) | Write the migration guide and run the compatibility matrix locally | 13 |

## Parallelism and execution

Start with two slots. Steps 03 through 06 can run independently after 02.
Steps 08 and 09 can run together. Keep the fleet checks serial. Run
`python3 scripts/plan_preflight.py plans/mcp-suite-contracts` before starting
and after editing the graph. Inspect the next batch with the runner's
`lib/pick_step.py explain plans/mcp-suite-contracts --max 2`.
Use Bash for the gates. The Windows driver uses the supplied shell setting.

Use an isolated parent Python environment with the orchestrator requirements
and the compatible archive requirements. Put its `python3` on PATH. Set
`REPOS_ROOT` to the clean canonical checkout parent, `RALPH_REPO` to the
runner and `RALPH_WORK` to a private directory outside the clones. Export
`ORCHESTRATOR_REPOS` explicitly. A step worktree has no sibling servers by
default. Set each peer interpreter explicitly for candidate worktrees.
Use synthetic files and separate state, input and derivative directories.

A gate that names a new module tests the code and tests that the step must
create. Do not run it as a planning check. Each step names its working files
and protected cases. The gate is the focused check. Record measured time alone
and under load on the first run. Budget small unit gates in seconds, peer
startup in minutes and the native wave in tens of minutes. Reduce concurrency
before raising timeouts. Do not treat a timeout or skip as proof.

## Implementation handoff after the catalog

Keep the original 137 entries in `contracts/baseline.json` as evidence.
Use a separate reviewed delta for new tools and changed signatures. Validate
the new entries with the same rules. Always compare live digests. Check the
digest of both schemas and the negotiated protocol as in `host.contract`.

- **03**. Give the seven seeds the same small, portable discovery code and
  a way to export each peer's public descriptors from the reviewed vocabulary.
  Keep the helper independent of the host, local paths and other checkouts.
  Include a test that validates its responses with the parent schema. Handle
  new discovery signatures explicitly. A live name alone grants no role.
- **07**. Keep the original and v1 workflow tests. Exercise a cold import
  of the server and the role compiler. The vocabulary reads constants from
  the bindings module. Avoid circular imports.
- **08 to 10**. Ship the portable helper and the peer's own descriptor data
  in each seed. Give each child the same request, digest, cursor and response
  examples. Generate each fixture from the parent code. Keep the peer usable
  without the parent or its plan folder. The first child step must include
  the generated plan index in its scope and run the index builder. Check the
  target Docker copy list, test discovery and schema snapshots. GPX copies
  named files and its package. Archive and mailbox copy top-level Python
  modules. Include the exact new WebP tool names, fields and public evidence
  shapes in both the producer and consumer instructions. Use synthetic data.
- **12**. Add only reviewed changes to the vocabulary and compiler. Exercise
  new tools through live discovery and the host. Preserve the existing
  baseline, alias, native arguments and negative tests. Verify the original
  gates for all updated helpers again.
- **14**. Run local integration checks on the exact peer revisions. Test
  with both an active and an archived plan path. Hosted product tests have
  only the orchestrator and archive checkouts. Keep the real target parser
  and native tests mandatory in the local gates. Keep the ordinary unit
  tests portable. Never treat a missing prerequisite as a passing check.

## Test schedule

| Level | Command or owner | When |
| --- | --- | --- |
| Focused | The single-line gate in each step | Before recording evidence |
| Owed | `full` in `test-levels.toml` | Before merging steps marked full or matching a sensitive path |
| Child | Each target's own preflight, focused gates, full level and contract checks | Before accepting that child head |
| Parent | The complete `full` level, `python3 -m unittest -v`, both smoke modes and the live acceptance checks | Frozen plan head |
| Hosted | Context and both workflow matrix jobs plus each changed peer's own jobs | Exact PR head, again on changes |

The template suite under `tests/` omits the root server tests. Keep both.
Steps 01 and 06 add fixture or check infrastructure. Steps 03, 04, 05 and 07
change shared boundaries. Steps 10, 12, 13 and 14 affect cross-repository
checks. They owe full validation. No regression level is declared here.

## Risks and recovery

- Preserve existing schema snapshots and negative tests. A later registration
  can affect name lists and fixtures. Update setup only where a step names
  those files. Never weaken an assertion to accept a mismatch.
- One child per repository owns discovery and any domain work. Dispatch only
  after the seeds validate. Resume the same wave after interruption. If the
  base or seed changed, reconcile the recorded identity before retrying.
- A verified candidate and a published revision are different. Review the
  child PRs individually. With squash merges compare the original PR head,
  merged tree and current base. An ancestry check alone cannot prove tree
  equivalence. Rerun the matrix before enabling a new route.
- Roll out readers first. Keep v1 requests opt-in. Roll back by disabling the
  new view, restoring the last compatible reviewed revisions and refreshing
  clients. Retain receipts. Replan stale jobs after inspection. Never retry
  an uncertain write or use a lower proof level to authorize replacement.
