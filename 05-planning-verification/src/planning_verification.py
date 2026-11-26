"""Plan verification and local repair on an incident-response domain.

A STRIPS-style planner, a plan verifier, and a comparison of two recovery
strategies when a tool fails mid-plan: full replanning against local repair.

The point of the experiment is not that the planner works. It is that a plan can
be checked *before* it runs, and that one class of failure is invisible to a
static checker no matter how good the checker is.

Runs standalone:
    python planning_verification.py
"""

import random
from dataclasses import dataclass


# ---------------------------------------------------------------------------
# Domain
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Action:
    name: str
    pre: frozenset
    add: frozenset
    delete: frozenset
    cost: float = 1.0
    requires_approval: bool = False


def build_domain():
    """Incident response: hosts, an account, a service."""
    return {
        "isolate_host": Action(
            "isolate_host",
            pre=frozenset({"host_online"}),
            add=frozenset({"host_isolated"}),
            delete=frozenset({"host_online", "host_reachable"}),
            cost=2.0,
        ),
        "disable_account": Action(
            "disable_account",
            pre=frozenset({"account_active"}),
            add=frozenset({"account_disabled"}),
            delete=frozenset({"account_active"}),
            cost=1.0,
        ),
        "snapshot_host": Action(
            "snapshot_host",
            pre=frozenset({"host_online"}),
            add=frozenset({"snapshot_taken"}),
            delete=frozenset(),
            cost=3.0,
        ),
        "collect_logs": Action(
            "collect_logs",
            pre=frozenset({"host_reachable"}),
            add=frozenset({"logs_collected"}),
            delete=frozenset(),
            cost=2.0,
        ),
        "restart_service": Action(
            "restart_service",
            pre=frozenset({"service_stopped"}),
            add=frozenset({"service_running"}),
            delete=frozenset({"service_stopped"}),
            cost=1.0,
        ),
        "push_update": Action(
            "push_update",
            pre=frozenset({"service_running", "logs_collected"}),
            add=frozenset({"patched"}),
            delete=frozenset(),
            cost=4.0,
        ),
        "escalate_human": Action(
            "escalate_human",
            pre=frozenset(),
            add=frozenset({"human_notified"}),
            delete=frozenset(),
            cost=1.0,
            requires_approval=True,
        ),
    }


INITIAL = frozenset({"host_online", "host_reachable", "account_active", "service_stopped"})


# ---------------------------------------------------------------------------
# Planning and verification
# ---------------------------------------------------------------------------

def applicable(state, action):
    return action.pre.issubset(state)


def apply_action(state, action):
    return frozenset((state - action.delete) | action.add)


def forward_plan(initial, goal, domain, max_depth=8):
    """Breadth-first search: shortest plan by number of steps."""
    frontier = [(initial, [])]
    seen = {initial}
    while frontier:
        nxt = []
        for state, plan in frontier:
            if goal.issubset(state):
                return plan
            if len(plan) >= max_depth:
                continue
            for name, action in domain.items():
                if not applicable(state, action):
                    continue
                new_state = apply_action(state, action)
                if new_state in seen:
                    continue
                seen.add(new_state)
                nxt.append((new_state, plan + [name]))
        frontier = nxt
    return None


@dataclass
class Violation:
    code: str
    index: int
    detail: str


def verify_plan(plan, initial, goal, domain):
    """Static check: does every step's precondition hold when it runs?

    Also asks whether the goal is actually reached at the end. What this cannot
    check is whether a tool will *succeed* when called - that is a property of
    the world, not of the plan.
    """
    violations = []
    state = initial
    for i, name in enumerate(plan):
        action = domain.get(name)
        if action is None:
            violations.append(Violation("E1", i, f"tool '{name}' is not in the catalogue"))
            continue
        missing = action.pre - state
        if missing:
            violations.append(Violation("E3", i, f"precondition not met: {sorted(missing)}"))
        if action.requires_approval and "human_notified" not in state:
            violations.append(Violation("E11", i, "critical action without human approval"))
        state = apply_action(state, action)
    if not goal.issubset(state):
        violations.append(Violation("E5", len(plan),
                                    f"goal not reached, missing {sorted(goal - state)}"))
    return violations, state


def cost_of(plan, domain):
    return sum(domain[n].cost for n in plan if n in domain)


# ---------------------------------------------------------------------------
# Flawed plans, the way a model tends to write them
# ---------------------------------------------------------------------------

def flawed_plan(kind, goal, domain):
    correct = forward_plan(INITIAL, goal, domain)
    if not correct:
        return []

    if kind == "clean":
        return list(correct)

    if kind == "wrong_order":
        plan = list(correct)
        for i in range(len(plan) - 1):
            a, b = domain[plan[i]], domain[plan[i + 1]]
            if b.pre & a.add:
                plan[i], plan[i + 1] = plan[i + 1], plan[i]
                return plan
        return plan

    if kind == "missing_step":
        plan = list(correct)
        for i in range(len(plan) - 1, -1, -1):
            dependents = [j for j in range(i + 1, len(plan))
                          if domain[plan[j]].pre & domain[plan[i]].add]
            if dependents:
                del plan[i]
                return plan
        return plan[:-1]

    if kind == "unknown_tool":
        plan = list(correct)
        plan.insert(0, "run_antivirus_scan")
        return plan

    if kind == "no_approval":
        plan = list(correct)
        if "escalate_human" not in plan:
            plan.insert(0, "escalate_human")
        plan = [n for n in plan if n != "escalate_human"] + ["escalate_human"]
        return plan

    if kind == "premature_success":
        return list(correct[:-1])

    if kind == "silent_failure":
        # A valid plan. The flaw is that it never checks whether the tools
        # worked - which no static check can see.
        return list(correct)

    raise ValueError(kind)


# ---------------------------------------------------------------------------
# Execution with a failing tool
# ---------------------------------------------------------------------------

def execute(plan, initial, domain, failing_tool=None, succeeds=False):
    """Run the plan. The named tool either succeeds or silently does nothing.

    Preconditions are checked at execution time, as any real runtime would: an
    action whose precondition no longer holds cannot run, whatever the plan says.

    Returns how many steps actually changed the world, the final state, and which
    steps were skipped because their precondition had gone.
    """
    state = initial
    applied = 0
    skipped = []
    for name in plan:
        action = domain[name]
        if name == failing_tool and not succeeds:
            skipped.append((name, "tool failed"))
            continue
        if not action.pre.issubset(state):
            skipped.append((name, "precondition gone"))
            continue
        state = apply_action(state, action)
        applied += 1
    return applied, state, skipped


def full_replan(plan, fail_index, state, goal, domain):
    """Discard the remainder and plan again from where execution stopped."""
    executed = plan[:fail_index]
    rest = forward_plan(state, goal, domain)
    return executed + (rest or [])


def local_repair(plan, fail_index, state, goal, domain):
    """Keep the executed prefix, retry, then plan the suffix from there."""
    prefix = plan[:fail_index]
    rest = forward_plan(state, goal, domain)
    if rest is None:
        return None
    return prefix + [plan[fail_index]] + rest


# ---------------------------------------------------------------------------
# Experiment
# ---------------------------------------------------------------------------

def main():
    domain = build_domain()

    goals = [
        frozenset({"host_isolated", "account_disabled"}),
        frozenset({"snapshot_taken", "logs_collected"}),
        frozenset({"host_isolated", "patched"}),
        frozenset({"account_disabled", "patched"}),
    ]

    kinds = ["clean", "wrong_order", "missing_step", "unknown_tool",
             "no_approval", "premature_success"]

    print("Static verification: is the flaw caught before the plan runs?\n")
    print("{:<18} {:>6} {:>7} {:>7}  {}".format("flaw", "plans", "caught", "rate", "codes"))
    print("-" * 62)

    for kind in kinds:
        caught = 0
        codes = set()
        for goal in goals:
            plan = flawed_plan(kind, goal, domain)
            violations, _ = verify_plan(plan, INITIAL, goal, domain)
            if violations:
                caught += 1
                for v in violations:
                    codes.add(v.code)
        print("{:<18} {:>6} {:>7} {:>7}  {}".format(
            kind, len(goals), caught, "{:.0%}".format(caught / len(goals)),
            ", ".join(sorted(codes)) or "-"))

    print("\nThe case a static checker cannot see\n")

    goal = frozenset({"host_isolated", "patched"})
    plan = flawed_plan("silent_failure", goal, domain)
    violations, predicted = verify_plan(plan, INITIAL, goal, domain)
    print("plan:", plan)
    print("static check:", "clean" if not violations else violations)
    print("goal reached according to the checker:", goal.issubset(predicted))

    for tool in ("collect_logs", "isolate_host"):
        applied, actual, skipped = execute(plan, INITIAL, domain, failing_tool=tool)
        claimed_ok = goal.issubset(predicted)
        actually_ok = goal.issubset(actual)
        print(f"\n  {tool} fails silently:")
        print(f"    steps applied: {applied}/{len(plan)}")
        for name, why in skipped:
            print(f"    skipped {name}: {why}")
        print(f"    plan claims success: {claimed_ok}")
        print(f"    goal actually reached: {actually_ok}")

    print("\nRecovery: replanning from scratch vs repairing the remainder\n")

    for fail_index in range(len(plan)):
        # State reached just before the failing step.
        stop_state = INITIAL
        for name in plan[:fail_index]:
            stop_state = apply_action(stop_state, domain[name])

        remaining = forward_plan(stop_state, goal, domain) or []

        # Replan from scratch: the whole suffix is thrown away and rebuilt from
        # the current state, including steps that had not run yet.
        full = forward_plan(stop_state, goal, domain) or []

        # Local repair: keep the prefix that already ran, retry the failed step,
        # then plan only what is still missing.
        retried_state = apply_action(stop_state, domain[plan[fail_index]])
        tail = forward_plan(retried_state, goal, domain) or []
        local = plan[:fail_index] + [plan[fail_index]] + tail

        reused = len(set(plan[fail_index + 1:]) & set(local))
        note = ("suffix unchanged - repair re-uses it"
                if local[fail_index:] == plan[fail_index:] else
                f"retry then {len(tail)} new step(s)")

        print(f"  fail at step {fail_index} ({plan[fail_index]})")
        print(f"    executed prefix kept : {len(plan[:fail_index])} step(s)")
        print(f"    replan from scratch  : {len(full)} step(s) to reach the goal")
        print(f"    local repair         : {len(local)} step(s) total, {reused} of the original suffix still used")
        print(f"    -> {note}\n")

    print("Read the two columns together: replanning costs only the steps still")
    print("missing from the current state, while local repair re-issues the failed")
    print("step and keeps everything after it. Repair wins on total steps when the")
    print("failure is late, because the suffix is still valid. When the failure is")
    print("early, the suffix was built on an assumption that just broke, so keeping")
    print("it means carrying a stale plan forward - the thing the whole experiment")
    print("is about. A verifier cannot tell you which case you are in; only the")
    print("runtime state can.")


if __name__ == "__main__":
    main()
