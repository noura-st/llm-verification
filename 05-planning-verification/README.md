# 05 — Verifying agent plans before they run

## The question

An LLM agent that can call tools will produce a plan. The plan looks reasonable.
**Can you tell whether it is valid without running it?**

Running it is a bad test, because the failures are exactly the ones you cannot
afford in an incident. A plan that isolates the wrong server, or reports success
before the goal is reached, does damage while you are checking.

So: model the tools with preconditions and effects (STRIPS), and check the plan
against the model before any of it executes.

## What it does

A small incident-response domain — seven actions over hosts, an account and a
service. Each has a precondition, an add set, a delete set, and a cost. A
breadth-first planner produces valid plans; a verifier checks a given plan step by
step and reports coded violations.

Six classes of plan defect are generated the way a model tends to produce them:

| Defect | What it looks like |
|---|---|
| `clean` | correct plan, for the control group |
| `wrong_order` | two dependent steps swapped |
| `missing_step` | a step another step depends on is absent |
| `unknown_tool` | a tool that is not in the catalogue |
| `no_approval` | a critical action without human sign-off |
| `premature_success` | the plan ends before the goal is reached |

## What the numbers say

Four goals per defect class:

| Defect | Plans | Caught | Rate | Codes |
|---|---|---|---|---|
| clean | 4 | 0 | 0% | — |
| wrong_order | 4 | 2 | 50% | E3 |
| missing_step | 4 | 4 | 100% | E3, E5 |
| unknown_tool | 4 | 4 | 100% | E1 |
| no_approval | 4 | 4 | 100% | E11 |
| premature_success | 4 | 4 | 100% | E5 |

Two of these are worth a second look.

**`wrong_order` catches only half.** A swap only fails the check when the second
step's precondition actually depended on the first — and in this domain not every
adjacent pair is dependent. A verifier therefore under-reports ordering defects,
which matters because ordering defects are the most common thing a model gets
wrong. The check is sound (it never flags a good plan) but incomplete.

**`premature_success` is caught here**, because this verifier also checks that the
goal is *reached* at the end, not just that each step was legal. A verifier that
stopped at precondition checking would pass it. Which brings us to the real limit:

## The failure no static check can see

A plan can be perfectly valid and still fail, because a tool can fail at runtime.
The plan never asked whether the tool worked.

```
plan: collect_logs -> isolate_host -> restart_service -> push_update
static check: clean
goal reached according to the checker: True
```

Now let `collect_logs` fail silently:

| | result |
|---|---|
| steps applied | 2 of 4 |
| skipped | `collect_logs` (tool failed), `push_update` (precondition gone) |
| plan claims success | yes |
| goal actually reached | **no** |

`push_update` needed `logs_collected`. When the log collection failed, that
precondition disappeared and the step could not run — and the plan carried on
regardless, because nothing was watching.

**This is the limit of static verification, and it is a real one.** The defect is
not in the plan; it is in the gap between the plan and the world. Catching it needs
a runtime monitor that checks postconditions after each step, which is a different
kind of check. Locating that boundary is the point of the experiment — and it is
where a plan verifier stops and an execution monitor has to start.

## Recovery: replan or repair

When a step fails, two strategies:

- **Full replanning** — discard the remainder, plan again from the current state.
- **Local repair** — keep the executed prefix, retry the failed step, plan the suffix.

| Fail at | Prefix kept | Replan | Repair | Suffix still valid |
|---|---|---|---|---|
| step 0 (`collect_logs`) | 0 | 4 steps | 4 steps | 3 of 4 re-used |
| step 1 (`isolate_host`) | 1 | 3 steps | 4 steps | 2 of 4 re-used |
| step 2 (`restart_service`) | 2 | 2 steps | 4 steps | 1 of 4 re-used |
| step 3 (`push_update`) | 3 | 1 step | 4 steps | 0 of 4 re-used |

Repair always costs the full four steps because it re-issues everything; replanning
costs only what is still missing. So why repair at all?

Because total steps is the wrong metric. Repair keeps work that was **already
executed and is still valid** — you cannot un-run `isolate_host`. Its value is not
doing less work, it is not redoing work the world has already seen. Replanning is
cheaper on paper and would repeat actions that already happened, which in an
incident is a side effect, not a saving.

The trade turns on one question: **is the prefix still valid after this failure?**
Late failures usually leave it intact. Early failures — a failed `collect_logs`
before anything else ran — mean every assumption behind the suffix is now suspect,
and repair just carries a stale plan forward.

A verifier cannot answer that question. Only the runtime state can.

## Files

```
src/planning_verification.py   domain, planner, verifier, recovery comparison
```

**Python 3.8+**, standard library only — no packages to install. The domain,
planner and verifier are all in one file and generate their own scenarios.

## What I would take further

**The domain is small enough to be exhaustive.** Seven actions and four initial
facts means the state space is trivial, so the planner cannot be tested against a
case where search actually struggles. Real incident domains have dozens of hosts
and hundreds of facts, and the interesting question there — does verification scale
— is untouched by this.

**The preconditions are boolean.** Real tool calls have parameter preconditions
(cannot snapshot a host that is already isolated *by this same operator*), and the
hard failures are often about arguments rather than states. Adding typed parameters
would make E2 (wrong parameter) expressible; right now it is not modelled at all.

**What would close the gap:** a runtime monitor that records each action's actual
postcondition and compares it to the predicted one. That catches silent tool failure
without touching the verifier, and it is maybe forty lines. It is the natural next
step, and the reason this study stops where it does: the aim was to locate the
boundary between what a plan can prove and what only execution can.
