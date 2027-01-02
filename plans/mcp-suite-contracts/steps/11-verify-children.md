---
id: 11-verify-children
status: done
depends_on: [07b-selection, 10-host-seed]
requirements: [S1, S2, S3, S4, S5, S6]
touches:
  - plans/mcp-suite-contracts/steps/11-verify-children.md
lane: peer-wave
agent: operator
gate: python3 "$RALPH_REPO/lib/fanout.py" verify --plan-dir plans/mcp-suite-contracts --wave peers
claimed_by: operator
claimed_at: "2027-01-02T04:30:02Z"
evidence: gate passed 2027-01-02 at tree 25e1a4867c76 (operator step, driver-verified)
---

# Verify the operator-run peer wave

## Change

This is the operator boundary. In the parent plan checkout, use the exported
paths in [the plan](../plan.md). Confirm the target set and review the seeds.
Use the [fan-out guide](https://github.com/dullroar/ralph-looper/blob/main/docs/fanout.md)
for the current driver. Run these commands in Bash from that checkout.

```bash
plan="$PWD/plans/mcp-suite-contracts"
driver="$RALPH_REPO/lib/fanout.py"
python3 "$driver" ready --plan-dir "$plan" --wave peers
python3 "$driver" run --plan-dir "$plan" --wave peers --agent codex --jobs 2
python3 "$driver" status --plan-dir "$plan" --wave peers
python3 "$driver" verify --plan-dir "$plan" --wave peers
```

Only the operator may provision or run children. Read each command result
before continuing. Stop on a failed preflight. Use the same wave to resume.
Discharge any owed producer contracts against the declared consumers before
acceptance. Keep logs and credentials out of the parent. The driver checks
the gate again in a fresh worktree. A waiting operator step remains pending.

## Done when

All seven child heads have verified gates, full-level evidence where required
and no outstanding contract checks. This step does not merge or publish.

## Record

The driver records the gate result. Keep the private wave state outside Git.

## Resume notes

(none)
