# 04 — Social-engineering text as first-order logic

## The problem I wanted to work on

The usual way to detect a phishing message is a classifier: features in, probability
out. It works, but when it says "87% phishing" there is no answer to *why*, and no
way to add a rule without retraining.

The other way is symbolic: turn the message into facts, write defence rules as
logical implications, and let a chaining engine derive whether the message is risky.
Then the answer is a proof you can read, and a new rule is one line.

I wanted to see where that approach breaks, and it breaks in an interesting place:
**the rule set itself.** Give a model a few dozen Horn clauses and ask it to complete
them, and you get rules that loop, rules that overgeneralise, and rules that reason
about things that are not there.

## How I modelled it

Messages come in as CSV rows with extracted features — sender-domain mismatch,
urgency language, link present, credential request, first-contact, and so on. Those
become ground facts.

Defence rules are definite clauses in Prolog style:

```prolog
high_risk(M) :- urgency(M), credential_request(M).
needs_review(M) :- high_risk(M), not(verified(M)).
```

Three inference engines over the same rule base:

- **Forward chaining** — derive everything derivable, see what the message becomes
- **Backward chaining** — ask "is this message risky?" and get the supporting chain
- **Resolution** — check the rule set for contradictions; a set that derives both
  `risky(m)` and `not(risky(m))` is broken regardless of the message

## What went wrong, and what I did

**E5 — infinite loop.** The generated rule set had a cycle: `suspicious` implied
`needs_human_review`, and `needs_human_review` implied `suspicious`. Naive forward
chaining has no memory of what it has already derived, so it re-derives forever. The
fix is a visited set: each new fact goes into a `set`, and a rule only fires when it
would add something new. That terminates, and it also shows which rule was
responsible, so I deleted it.

**E7 — overgeneralisation (a quantifier error).** The model wrote:

```prolog
safe(M) :- link(M).
```

"Has a link" as a *sufficient* condition for "safe". That is backwards — the presence
of a link is at best neutral, often suspicious. A single wrong implication like this
plus a naive chaining engine produced 848 derived facts from a rule base that should
produce 45. The rule was deleted.

**E6 — unsafe negation.** `not(high_risk)` in Prolog means "cannot be proven high
risk", not "is low risk". Under the closed-world assumption those are the same; in
security they are opposites. A message nobody has evidence about is **unknown**, not
**safe**. The fix: absence of evidence routes to `needs_human_review`, never to
`safe`.

## What the numbers say

Four rule sets over the same messages:

| Model | Facts derived | Iterations | Loop detected | Contradictions | Time |
|---|---|---|---|---|---|
| B — naive chaining + buggy rules | 848 | 20 | yes | 8 | 30.2 ms |
| C — safe chaining + buggy rules | 53 | 4 | no | 8 | 0.6 ms |
| G — safe chaining + fixed rules | 45 | 2 | no | **0** | 0.4 ms |

Reading across the rows:

**B to C isolates the chaining fix.** Same broken rules, but the visited set stops
the loop: 848 facts become 53, 20 iterations become 4, 30 ms becomes 0.6 ms. The
contradictions stay at 8 — the loop was hiding them, not causing them.

**C to G isolates the rule fix.** Contradictions go 8 → 0, iterations 4 → 2. The
8 contradictions were all consequences of the four bad rules, and once the rules are
correct the engine reports a consistent rule base.

Neither fix alone is enough. Safe chaining on broken rules gives you a fast answer
that is wrong; correct rules with naive chaining gives you a correct answer that
never arrives.

## Files

```
src/rules_clean_base.pl   the starter rule set, unmodified
src/rules_buggy.pl        after the LLM completed it (E5, E6, E7 present)
src/raw_llm_rules.pl      the model's raw output
src/rules_fixed.pl        my correction
src/starter_fol.py        chaining and resolution engines
results/messages.csv      the messages and their extracted features
results/results.csv       the four models compared
figures/iterasyon_analizi.png    iterations and loop behaviour
figures/celiski_analizi.png      contradiction count by rule set
```

## Environment

The rule sets are **Prolog** — no Python, no packages. They load in **SWI-Prolog**
8.x, e.g. `swipl rules_fixed.pl`, and can be queried directly with
`?- high_risk(m1).`

`results/messages.csv` holds the extracted features and `results/results.csv` the
four rule-set comparison, so the numbers can be read without a Prolog install.


## What I would do differently

**The "safe because it has a link" rule is the conspicuous version.** It reads as
obviously wrong, which makes it a useful first case but a weak test: a rule that any
reviewer would catch does not tell you much about whether the method generalises. A
subtler one — `safe(M) :- reputable_sender(M)`, where "reputable" is itself inferred
from the display name — would be a fairer probe of whether symbolic verification
catches the *class* of error rather than this instance of it.

**Resolution could do more work.** I used it to count contradictions, which tells you
the rule set is broken but not which clauses are responsible. A minimal unsatisfiable
subset would point at the offending rules directly, and that is a much more useful
output than a count.
