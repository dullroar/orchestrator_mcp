---
gist: "Read me when: you need mbox discovery and verified handoffs for mailbox pages and review indexes."
---

# Mailbox suite contracts v1

## Approach

Use the local MCP server and [the requirements](spec.md). The keys in
[descriptors.json](fixtures/descriptors.json) are the complete `mbox`
roster. Each entry maps roles to native fields. Keep its options, limits,
units, privacy, proof and effect. Use the public server ID and exact tool
name together. Never dispatch a bare name or use discovery as permission.

Docker copies top-level Python modules only. Embed test examples in
`test_mail.py`. The full level runs this module with the project virtual
environment. Generic discovery under `tests/` does not run mail tests.

## Steps

| Step | Goal | Depends on |
| --- | --- | --- |
| [01-discovery](steps/01-discovery.md) | Serve the v1 roster and preserve old clients. | none |
| [02-handoff](steps/02-handoff.md) | Verify mailbox pages and review indexes. | 01-discovery |

## Parallelism

Run in order. The second step uses the first step's contracts.
Run `python3 scripts/plan_preflight.py plans/suite-contracts-v1` before work.

## Test schedule

Use the target requirements and native tools for the focused gates.
Use the project `.venv` for mail tests.
Each gate names its test owners. Both steps request `full` before merge.
Run the full level in `test-levels.toml` again on the combined head.
Include both the template suite and `test_mail`.
A missing tool or skipped required test leaves the check open.

## Risks

Schema drift can give a client the wrong arguments. Fail closed on a
mismatch. Keep the old interfaces available. Hold a changed file or
uncertain write for review. Never retry a write automatically.
