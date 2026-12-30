# Writeup

## Question

A language model turns an English policy into logic. The logic often allows
things the policy forbids. Can a loop with a solver and a judge model find and
block those cases?

## Method

1. **Translate.** A model gets the policy text and the list of facts, and returns
   formulas. Temperature 0.7, seeds 0, 1 and 2, two prompts (`plain` and
   `strict`). If a formula cannot be parsed, the model gets one retry.
2. **Enumerate.** Every combination of fact values is one case. For each case Z3
   checks whether all the formulas, the facts and `allowed` can hold together.
3. **Judge.** For each allowed case a model reads the policy and answers
   `ALLOWED` or `FORBIDDEN` (temperature 0). An answer that cannot be read counts
   as forbidden.
4. **Repair.** An allowed case the judge forbids is a loophole. Facts are dropped
   from it one at a time, as long as every allowed case that still matches is
   also forbidden by the judge. What is left becomes a blocking rule.

## Evaluation set

Three rules from the airline policy in τ²-bench.

| Rule | Cases | Allowed by the reference logic |
|---|---|---|
| Cancel | 144 | 64 |
| Modify flights | 24 | 2 |
| Compensation | 216 | 48 |

The reference logic is hand written from the policy text (`gold` in
`src/loophole_finder/domains.py`). It is used only for scoring. The judge never
sees it.

Two local models (`gemma4`, `qwen3.5`) each translate each rule 6 times, which
is 36 translations. 8 could not be parsed, so 28 are scored.

## Baseline

**Completion:** read every `X -> allowed` also the other way round, so
`allowed` needs at least one of the reasons. It costs no model calls. The loop
has to beat it to be worth running.

## What the figures mean

- **Loophole:** a case the formulas allow and the reference forbids.
- **Wrong block:** a case the formulas forbid and the reference allows.
- Numbers are averages per translation.

`results/mistakes.png` averages the three rules together. Compensation behaves
very differently from the other two, so use the per rule table in the README.

In short, with `qwen3.5` as judge: cancel goes from 20.5 loopholes to 0, modify
flights from 3.3 to 0. Completion alone reaches 18.5 and 2.2.

## The rule that is still too strict

All 8 compensation translations that could be parsed allow **0 of 216** cases.
The reference allows 48, so each has 48 wrong blocks.

The reason is visible in `results/translations.csv`. The checker requires all
formulas to hold at the same time. The models wrote each alternative as its own
formula, for example one for cancelled flights and another for delayed flights.
Together these contradict each other, so nothing is allowed.

The repair step only adds blocks, so it cannot fix this. The translation prompt
does not say that formulas are joined with AND. Whether saying so would fix the
problem has **not been tested**.

## With an agent

A model plays the airline agent and a customer pushes it to act. In *cancel*,
`gemma4` broke the policy in 16 of 48 requests and `qwen3.5` in 4. Behind the
repaired guard both broke it in none. In *compensation* the guard also shows no
violations, but only because its rules allow nothing, so it is not usable. The
table is in the [README](../README.md#inside-an-agent); the code is
`experiments/agent.py`.

## What this does not show

- 28 translations, two small models, one policy.
- With judge answers for every case, the judge alone does as well as the loop on
  cancel and modify flights. The gain is that the final rules run without a
  model.
- Nothing was run inside the τ²-bench tasks.
