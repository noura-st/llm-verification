"""Acting under uncertainty: Bayes update, value of information, POMDP.

A security alarm fires. It is not proof of an attack: sensors have false
positives, one is degraded, and the state is hidden. The question is whether to
act on the alarm or gather more evidence first - and the answer depends on
numbers a threshold rule never looks at.

Runs standalone:
    python bayes_pomdp_decision.py
"""

STATES = ["none", "low", "elevated", "compromise"]

PRIOR = {
    "none": 0.60,
    "low": 0.25,
    "elevated": 0.12,
    "compromise": 0.03,
}

# P(alarm | state)
SENSORS = {
    "sensitive": {"none": 0.05, "low": 0.35, "elevated": 0.80, "compromise": 0.95},
    "trigger":   {"none": 0.30, "low": 0.60, "elevated": 0.65, "compromise": 0.75},
    "degraded":  {"none": 0.20, "low": 0.25, "elevated": 0.30, "compromise": 0.35},
}

SEVERITY = {"none": 0.0, "low": 0.40, "elevated": 1.60, "compromise": 3.00}

# The middle action is deliberately weak: it is cheap, but it does not really
# stop a compromise. That is what creates a band where more information is worth
# paying for - without it, the choice between monitoring and isolating is obvious
# and no test can improve on it.
ACTIONS = {
    "monitor":     {"cost": 0.00, "strength": 0.00},
    "investigate": {"cost": 0.20, "strength": 0.20},
    "isolate":     {"cost": 0.55, "strength": 0.98},
}

# A test catches a real problem more often than it clears a false alarm, and a
# sharper test costs more. `sensitivity` is P(positive | threat present);
# `specificity` is P(negative | no threat).
TESTS = {
    "log_query":      {"cost": 0.04, "sensitivity": 0.72, "specificity": 0.52},
    "packet_capture": {"cost": 0.18, "sensitivity": 0.97, "specificity": 0.94},
}


# ---------------------------------------------------------------------------
# Bayes
# ---------------------------------------------------------------------------

def bayes_update(belief, sensor):
    """Posterior over hidden states given a positive reading."""
    likelihood = SENSORS[sensor]
    unnorm = {s: belief[s] * likelihood[s] for s in STATES}
    total = sum(unnorm.values())
    return dict(belief) if total == 0 else {s: unnorm[s] / total for s in STATES}


def expected_damage(belief):
    return sum(belief[s] * SEVERITY[s] for s in STATES)


def expected_utility(belief, action_name):
    action = ACTIONS[action_name]
    return -(expected_damage(belief) * (1.0 - action["strength"])) - action["cost"]


def best_action(belief):
    scores = {a: expected_utility(belief, a) for a in ACTIONS}
    name = max(scores, key=scores.get)
    return name, scores[name], scores


# ---------------------------------------------------------------------------
# Value of information
# ---------------------------------------------------------------------------

def threat_mass(belief):
    """Total probability that anything is wrong."""
    return sum(belief[s] for s in STATES if s != "none")


def posterior_after_test(belief, test_name, positive):
    """Posterior after a test reading, using sensitivity and specificity."""
    test = TESTS[test_name]
    sens, spec = test["sensitivity"], test["specificity"]

    unnorm = {}
    for s in STATES:
        is_threat = s != "none"
        if positive:
            p_read = sens if is_threat else (1.0 - spec)
        else:
            p_read = (1.0 - sens) if is_threat else spec
        unnorm[s] = belief[s] * p_read

    total = sum(unnorm.values())
    if total == 0:
        return dict(belief)
    return {s: unnorm[s] / total for s in STATES}


def p_positive(belief, test_name):
    """Predictive probability the test comes back positive."""
    test = TESTS[test_name]
    mass = threat_mass(belief)
    return mass * test["sensitivity"] + (1.0 - mass) * (1.0 - test["specificity"])


def voi(belief, test_name):
    """Expected gain from testing, net of cost."""
    _, current, _ = best_action(belief)
    p_pos = p_positive(belief, test_name)

    _, util_pos, _ = best_action(posterior_after_test(belief, test_name, True))
    _, util_neg, _ = best_action(posterior_after_test(belief, test_name, False))

    return (p_pos * util_pos + (1 - p_pos) * util_neg) - current - TESTS[test_name]["cost"]


def pomdp_step(belief):
    """Take the action now, or run the test with the best value of information."""
    act_name, act_val, _ = best_action(belief)
    best_test, best_gain = None, float("-inf")
    for test_name in TESTS:
        gain = voi(belief, test_name)
        if gain > best_gain:
            best_test, best_gain = test_name, gain
    return ("act", act_name, act_val) if best_gain <= 0 else ("test", best_test, best_gain)


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def main():
    base = dict(PRIOR)

    print("Belief over hidden states, and what each sensor does to it\n")
    header = "{:<12} {:>7} {:>7} {:>8} {:>11} {:>8}".format(
        "sensor", "none", "low", "elev", "compromise", "damage")
    print(header)
    print("-" * len(header))

    def row(label, b):
        print("{:<12} {:>7.3f} {:>7.3f} {:>8.3f} {:>11.3f} {:>8.3f}".format(
            label, b["none"], b["low"], b["elevated"], b["compromise"],
            expected_damage(b)))

    row("prior", base)
    for name in SENSORS:
        row(name, bayes_update(base, name))

    lo = min(bayes_update(base, s)["compromise"] for s in SENSORS)
    hi = max(bayes_update(base, s)["compromise"] for s in SENSORS)
    print()
    print("The same alarm leaves P(compromise) between {:.3f} and {:.3f}".format(lo, hi))
    print("depending on which sensor fired. A threshold rule that ignores the")
    print("source discards that difference.\n")

    print("Action choice under each posterior\n")
    head = "{:<12} {:>12} {:>10}  {}".format("sensor", "best action", "utility", "reason")
    print(head)
    print("-" * len(head))
    for name in SENSORS:
        post = bayes_update(base, name)
        act, val, _ = best_action(post)
        reason = ("damage too low to justify the cost" if act == "monitor"
                  else "expected damage outweighs the cost")
        print("{:<12} {:>12} {:>10.3f}  {}".format(name, act, val, reason))

    print("\nValue of information, after each alarm\n")
    for sensor in ("sensitive", "trigger", "degraded"):
        belief = bayes_update(base, sensor)
        act, val, _ = best_action(belief)
        print(f"  {sensor} alarm -> acting now: {act} ({val:.3f})")
        for test in TESTS:
            gain = voi(belief, test)
            print(f"    {test:<16} VOI {gain:+.3f}   "
                  f"{'TEST FIRST' if gain > 0 else 'act now'}")
        print()

    print("Acting vs testing as the belief becomes more decisive\n")
    head = "{:<9} {:<20} {:>7} {}"
    print(head.format("P(threat)", "reading", "choice", "value"))
    print("-" * 56)

    for suspicion in [0.02, 0.10, 0.20, 0.30, 0.45, 0.60, 0.75, 0.90]:
        belief = {
            "none": 1 - suspicion,
            "low": suspicion * 0.45,
            "elevated": suspicion * 0.38,
            "compromise": suspicion * 0.17,
        }
        kind, name, val = pomdp_step(belief)
        reading = ("nothing here" if suspicion < 0.1 else
                   "ambiguous" if suspicion < 0.5 else "likely real")
        print("{:<9.2f} {:<20} {:>7} {} ({:+.3f})".format(
            suspicion, reading, kind, name, val))

    print()
    print("The switch points are the result:")
    print("  - Low suspicion: acting is cheapest, and a test costs more than the")
    print("    uncertainty it would remove.")
    print("  - Ambiguous band: the sharp test pays for itself, because it can")
    print("    change the action. The cheap test often cannot, so its value is")
    print("    negative even at a fraction of the price.")
    print("  - High suspicion: the belief is already decisive; testing delays a")
    print("    decision that is effectively made.")
    print()
    print("That is the kind of answer a fixed threshold cannot give: not 'alarm")
    print("above 0.7, isolate', but 'alarm above 0.7 from this sensor, and only")
    print("after one check, because the check changes what I would do'.")


if __name__ == "__main__":
    main()
