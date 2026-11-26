# 06 — Deciding under uncertainty: act, or look first?

## The problem I wanted to work on

A security alarm fires. It is not proof of an attack — alarms have false positives,
sensors go blind, logs are incomplete. So you have a choice:

**Act now** on the alarm, or **gather more information first**.

Both are wrong sometimes. Acting on a false positive means isolating a service that
was fine — cost: downtime. Waiting on a real attack means it spreads — cost: damage.
And the information itself is not free: a log query or a packet capture costs time,
and during an incident time is the scarcest thing.

That is a decision problem with three parts: **what do I believe** (Bayes), **is
more information worth its cost** (value of information), and **what do I do when I
cannot observe the state directly** (POMDP).

## How I modelled it

**Belief.** Four hidden states — no threat, low, elevated, active compromise — with
priors. Each observation updates the belief:

```
b'(s) = α · O(o | s) · Σ_s' T(s | s', a) · b(s')
```

**Observation model.** Sensors are not reliable in a uniform way. One has a high
false-positive rate, one misses a fraction of real events, one is known to be
degraded. That matters: an alarm from a bad sensor carries less information than the
same alarm from a good one, and a model that treats them identically is wrong.

**Value of information.** Before running a test, compute whether the expected
improvement in decision justifies the cost:

```
VOI(test) = E[best utility after test] − best utility now − cost(test)
```

If that is negative, the right move is to act on what you already believe. Answering
"do not investigate further" is a legitimate result, and it is the one a
decision-theoretic model is uniquely good at.

**POMDP.** For the multi-step case: the agent cannot see the state, so it maintains a
belief and optimises over belief states rather than states. MDP is the special case
where the state is observable — comparing the two shows how much the hidden state
costs you.

## What went wrong, and what I did

The failure codes for this experiment are about **decisions**, not code:

**E1 — ignoring probabilities.** Treating the alarm as proof: `alarm → attack`. This
is the single most common failure in security response, human or model, and it makes
everything downstream wrong because the belief was never a belief.

**E2 — over-intervention.** Full isolation in response to a low-risk alert. The
isolated service costs more than the attack would have. The model did this because it
had no cost term for downtime — the same missing-term failure that shows up in
experiments 01 and 02.

**E6 — no information gathering.** Acting immediately in every case, never testing.
This looks decisive and is sometimes correct, but only by luck: the model was not
choosing not to test, it did not have the option in its model.

**E8 — ignoring service impact.** Evaluating an intervention by how well it stops
attacks, without counting what it breaks. An action that stops everything by taking
the network down is not a good action.

**E10 — numerical error.** Probability arithmetic done wrong — likelihoods that do
not sum to 1, posteriors computed without normalising. Silent, because the output
still looks like a probability.

## The result that matters

The value-of-information calculation is the part worth keeping. It says, in
numbers, something that experienced responders know but rarely formalise:

> Sometimes the correct response to an alarm is **not to act on it yet** — and
> sometimes the correct response is to act immediately without looking, because the
> test would cost more than the uncertainty it removes.

Both of those are answers a threshold-based system cannot give. A threshold says
"alarm > 0.7 → isolate". A decision model can say "alarm > 0.7 → isolate, *unless*
this is the degraded sensor and the service is customer-facing, in which case query
the logs first because the test pays for itself in 40 seconds".

## Files

```
src/bayes_pomdp_decision.py    belief update, Bayes net, VOI, MDP vs POMDP
```

The code was written in a notebook and is kept as extracted cells.

## Running it

```bash
cd 06-bayes-pomdp
pip install pandas numpy
python src/bayes_pomdp_decision.py
```

## What I would do differently

**The priors are made up.** They are plausible numbers, not measured base rates. The
entire conclusion depends on them — change the prior on "active compromise" and the
value-of-information answer changes with it. Without real incident data this is a
worked example, not a result.

**The action set is too coarse.** "Isolate" and "monitor" are the only options here,
but real response has a middle ground: rate-limit, isolate one segment, revoke a
single credential, put a host in a monitoring VLAN. Modelling those would make the
VOI calculation far more useful, because the interesting decisions are in that middle
ground, not between the extremes.

**Sensor reliability was treated as fixed.** In reality, a sensor's reliability is
something you learn over time — which is a second-order belief problem I did not
attempt.
