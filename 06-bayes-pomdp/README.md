# 06 — Deciding under uncertainty: act, or look first?

## The question

A security alarm fires. It is not proof of an attack — sensors have false positives,
one is degraded, and the true state is hidden. So there is a choice:

**Act now**, or **gather more evidence first**.

Both are wrong sometimes. Acting on a false positive isolates a service that was
fine. Waiting on a real attack lets it spread. And the information is not free:
a log query or a packet capture costs time, and during an incident time is the
scarcest thing there is.

That is a decision problem with three parts: **what do I believe** (Bayes), **is
more information worth its cost** (value of information), and **what do I do when I
cannot observe the state** (POMDP).

## What it does

**A belief over four hidden states** — nothing, low, elevated, compromise — updated
by each alarm through Bayes' rule.

**Three sensors with different reliability**, which is the part threshold rules
throw away:

| Sensor | P(compromise \| alarm) | Why |
|---|---|---|
| sensitive | 0.118 | rarely fires by accident |
| trigger | 0.052 | noisy, false positives common |
| degraded | 0.046 | barely informative either way |

The same alarm leaves `P(compromise)` between 0.046 and 0.118 depending on which
sensor fired — a factor of 2.5. A rule that says "alarm above 0.7, isolate"
discards that difference at the first step.

**Three actions with a cost and a strength**, including a middle option that is
cheap but genuinely insufficient. That weakness is deliberate: without it the choice
between monitoring and isolating would be obvious and no test could improve on it.

**Two tests** — a cheap one that is not very sharp, and an expensive one that is:

| Test | Cost | Catches a real problem | Clears a false alarm |
|---|---|---|---|
| `log_query` | 0.04 | 72% | 52% |
| `packet_capture` | 0.18 | 97% | 94% |

## The result worth keeping

Value of information is the point: it says in numbers when looking before acting
pays for itself. `P(threat)` is the mass on anything-but-nothing:

| P(threat) | Reading | Choice | Value |
|---|---|---|---|
| 0.02 | nothing here | act: monitor | −0.026 |
| 0.10 | ambiguous | act: monitor | −0.130 |
| 0.20 | ambiguous | act: monitor | −0.260 |
| 0.30 | ambiguous | **test: packet_capture** | +0.007 |
| 0.45 | ambiguous | **test: packet_capture** | +0.095 |
| 0.60 | likely real | **test: packet_capture** | +0.014 |
| 0.75 | likely real | act: isolate | −0.569 |
| 0.90 | likely real | act: isolate | −0.573 |

Three regimes, with a switch at each end:

**Low suspicion — act.** A test costs more than the uncertainty it would remove.
That is not indecision; it is the model saying the evidence is already sufficient.

**The ambiguous band, roughly 0.3 to 0.6 — test.** Here the sharp test pays for
itself, because it can change the decision. This is the band where a fixed threshold
does the most damage: a rule cannot tell you that *this* alarm, from *this* sensor,
at *this* confidence level, is worth one more look before you cut a service.

**High suspicion — act.** The belief is already decisive; a test delays a decision
you have effectively made, and during an incident that delay is itself the harm.

## The cheap test never pays — and why that is the right answer

`log_query` costs a quarter of `packet_capture` and is never worth running in any
scenario here. Its VOI is negative everywhere except a sliver at 0.40 where it
scrapes +0.010.

That is not a bug in the model, it is the model doing its job. A test is only worth
its cost if its result would change what you do. `log_query` is 52% specific — it
gives a positive reading on a quiet network more than half the time, so its output
barely moves the belief, so the action stays the same, so the test bought nothing.
Cheap and useless is still useless.

This is the sort of thing a cost-based model finds and intuition misses: the
instinct is that a cheap check is a low-risk thing to do. It is low-risk and it is
still a waste, because the metric is not "is it cheap" but "would it change my
mind".

## Files

```
src/bayes_pomdp_decision.py   belief update, Bayes net, VOI, decision table
```

**Python 3.8+**, standard library only — no packages to install. The priors,
likelihoods and costs are defined at the top of the file.

## What I would take further

**The priors are plausible, not measured.** They are the numbers an experienced
responder would guess, and the conclusion moves with them: a 2% base rate instead of
3% narrows and shifts the testing band. That makes this a worked demonstration of the
method rather than a calibrated result — the structure is the contribution, and the
numbers would be replaced by recorded incident rates in any real deployment.

**The action set is three points on a dial.** "Monitor", "investigate", "isolate"
stand in for a continuum: rate-limiting, segment isolation, single-credential
revocation, a monitoring VLAN. Those middle options are where response decisions
actually live, and modelling them would make the value-of-information calculation
more useful than a three-way choice can be.

**One step of lookahead, not a full POMDP solve.** `pomdp_step` compares acting now
against one test then acting. A proper solve would search belief states over a
horizon and could conclude that *two* tests together are worth their combined cost —
a case this cannot represent, because it only ever considers a single test. Closing
that needs a belief-tree search, and the useful thing to know is that the one-step
version already reproduces the trade-off the full model is for.
