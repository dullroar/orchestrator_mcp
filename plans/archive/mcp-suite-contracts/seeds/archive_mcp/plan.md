---
gist: "Read me when: you change archive discovery or the seven peer policies for suite contracts v1."
---

# Archive discovery and host policy

## Approach

Use the [archive roster](fixtures/descriptors.json) for public discovery.
Use the [policy expectations](fixtures/policies.json) only for tests.
Only `tool_policy.py` grants routes. See [the requirements](spec.md).
Docker copies top-level Python files. Keep the runtime and its tests
independent of the plan. Use constants for fixed data in those modules.

## Steps

| Step | Goal | Depends on |
| --- | --- | --- |
| [01-discovery](steps/01-discovery.md) | Serve archive discovery and check both extraction paths. | none |
| [02-host](steps/02-host.md) | Register eight additions and test host calls and handoffs. | 01-discovery |

## Parallelism

Run in order. Run `python3 scripts/plan_preflight.py plans/suite-contracts-v1`
before work.

## Test schedule

Each step changes top-level Python files. Run the focused gate in the
step. Both steps request the full level from `test-levels.toml` before
merge. Repeat it on the complete head. Include template tests, root
tests with the project virtual environment and smoke. A skipped required
check leaves acceptance open.

## Risks

A new route changes the exact counts in `test_tool_policy.py`. Step 02
owns that update and checks each old policy. Keep mismatches visible.
Preserve pending approvals and reject stale ones. Never retry a batch,
preview or write. Keep private evidence out of Git.
