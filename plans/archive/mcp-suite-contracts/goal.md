# One vocabulary for eight MCP servers

## Ralph loop prompt

> Work on `mcp-suite-contracts` in the assigned orchestrator worktree and branch.
> Read `AGENTS.md`, this goal, [the plan](plan.md), [the requirements](spec.md)
> and the assigned step. Check the actual callers before editing.
> Change only the step's `touches` and its own evidence. Use synthetic inputs.
> Run the full, unchanged step gate. On success record the command, result,
> date and revision in `evidence`, mark the step done and commit. Record
> remaining work in Resume notes. Keep unfinished work in progress. If an
> external dependency blocks the step, mark it blocked and name the dependency.
> Never edit another checkout from a parent step. Leave dispatch and
> publication to the operator. Keep private evidence outside Git.

## Goal

An agent can discover a task, choose the right server, supply valid inputs,
understand the result and pass verified artifacts to another tool. It can
tell when a route is unavailable and when a successful call is insufficient.
Keep the seven peers useful on their own. Apply the same discovery rules to
the orchestrator's own tools.

## Done when

- Every current tool has one qualified identity, a tested argument mapping
  and an explicit result contract. All 126 baseline peer operations and all
  eleven original workflow tools still work through their existing interfaces.
- The same discovery request works on all eight servers. Every advertised peer
  operation has a reviewed host route. The suite rejects missing, swapped,
  unsafe and stale contracts. Replay the examples with live peers.
- The checked WebP workflow proves pixel and embedded metadata preservation
  independently on supported fixtures. It holds every unsupported or
  unverifiable case. No test or workflow removes an original.
- All [acceptance checks](spec.md#acceptance) pass at the recorded revisions.

## Out of scope

No account access, global client changes, automated replacement or deletion,
new remote service, universal file converter or wholesale rename. This plan
does not authorize a release or a change to an active job.
