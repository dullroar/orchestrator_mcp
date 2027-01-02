# Give any agent a local passage matcher

## Goal

A client with only MCP discovery can find matching text, trace a quotation
through replies and see what changed. It can use short native calls or a
verified workflow. The caller needs no ad hoc parser, script or message body.

## Ralph loop prompt

> Use plan `text-match` in `orchestrator_mcp`. Read `AGENTS.md`, this goal,
> `plan.md`, `spec.md` and the assigned step. Work only on its branch and
> files in `touches` plus its evidence and status. Use synthetic data.
> Leave the existing suite rollout intact. Honor the prerequisites in the
> plan. Run the gate unchanged. Record revision, date, command and result.
> Commit. Set `done` only after success. On interruption set `in_progress`
> and write resume notes. If blocked, record the reason and set `blocked`.

## Done when

- The proposed `text_match` server works directly over stdio and through
  the host on Windows and Linux. Every new route has a reviewed policy.
- Both [workflow examples](./workflows.md) pass on synthetic inputs and
  refuse tampered artifacts. A five-client chain yields the expected ranges.
- Discovery distinguishes a byte match, a stripped body match, a shared
  passage and a reply relationship. Old clients still work.

## Out of scope

No deployment, registration change or repository creation in the planning
PR. No email account access, semantic inference, automatic deletion,
translation or general-purpose NLP command interface.
