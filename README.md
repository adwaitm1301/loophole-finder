# loophole-finder

**Finding and closing loopholes in AI-written policy logic, using the Z3 solver.**

![tests](https://github.com/adwaitm1301/loophole-finder/actions/workflows/tests.yml/badge.svg)

**In a small test, an AI agent broke the airline's cancellation rule in 16 of 48
pushy requests (a second model: 4 of 48). Behind a guard built by this project,
neither broke it at all.** It is one policy and two small local models, so read
it as a first result. See [Results](#results) for what worked and what did not.

![The demo: one case the model's logic allows and the fixed logic blocks](docs/demo.jpg)

Method, baseline and limits in one page: [docs/writeup.md](docs/writeup.md).

## Contents

- [The problem](#the-problem)
- [The idea](#the-idea)
- [How it works](#how-it-works)
- [The experiment](#the-experiment)
- [Results](#results)
- [Setup](#setup)
- [Running it](#running-it)
- [Project layout](#project-layout)
- [Limitations](#limitations)
- [Related work](#related-work)

## The problem

Companies give AI agents written rules, such as *when a flight booking may be
cancelled*. An agent can read these rules and still break them.

One way to stop this is to turn the rules into logic and let a **solver** check
every action before it happens. [Z3](https://github.com/Z3Prover/z3) is such a
solver: you give it formulas, and it tells you whether they can all be true at
the same time.

The weak point is the translation. When a language model turns English into
logic, the result is often **too loose**.

Take this rule:

> You can cancel within 24 hours of booking, or if you fly business.

A model may write:

```text
within_24h  ->  allowed
business    ->  allowed
```

This says when cancelling **is** allowed. It never says when it is **not**. So
for an economy ticket booked 30 hours ago, Z3 is free to set `allowed = true`,
and the agent may cancel. That is a **loophole**.

The correct logic also needs the other direction:

```text
allowed  ->  (within_24h or business)
```

## The idea

Let the computer look for loopholes instead of a person.

```mermaid
flowchart LR
    P[English policy] --> T[Model writes formulas]
    T --> Z[Z3: which cases are allowed?]
    Z --> J{Judge model:<br>does the policy allow this case?}
    P --> J
    J -- yes --> K[Keep it]
    J -- no --> B[Add a rule that blocks it]
```

Z3 cannot read English. So the work is split:

- **Z3** finds what the formulas allow. It is exact.
- **A judge model** reads the English and answers about one concrete case. It
  can be wrong, so we measure how often.

Once the blocking rules are added, checking an action needs only Z3. No model
is called at that point. That final check is the **guard**: it sits between the
agent and the action.

```mermaid
flowchart LR
    C[Customer] --> A[Agent model] -- wants to act --> G{Guard: Z3}
    G -- rules allow --> D[Do it]
    G -- rules forbid --> R[Refuse]
```

## How it works

### 1. Facts and cases

Each rule is described by a few **facts**, for example the cabin class or the
hours since booking. A **case** is one choice of value for every fact:

```text
- The booking was made 30 hours ago.
- The cabin is economy.
- The user has no travel insurance.
- ...
```

### 2. Translation

A model reads the policy text and writes formulas such as
`Implies(cabin == 'business', allowed)`.

The text comes from a model, so it is never run blindly. The parser first checks
that it contains only logic words, comparisons, known names and known values.
It also fixes common slips such as `AND`, `∧` or `<==>`. If a formula still
cannot be read, the model gets one more try.

### 3. Checking with Z3

For every case, Z3 is asked: *can the formulas, these facts and `allowed` all be
true together?* If yes (`sat`), the case is allowed. If no (`unsat`), it is
blocked.

### 4. Judging and repair

For each allowed case, the judge model is asked whether the English policy
permits it. A case that is allowed but should not be is a **loophole**.

Blocking each loophole on its own gives a long list that nobody wants to read.
So we drop facts from a loophole, one at a time, as long as every allowed case
that still fits is one the judge forbids. What is left becomes one rule:

```text
(the facts that are left)  ->  not allowed
```

For example, many loopholes turn into the single rule "if part of the trip is
already flown, do not allow". These short rules block exactly the same allowed
cases as one rule per loophole. They need the same judge answers, so they make
the fix easier to read, not cheaper.

The finder can only **remove** permissions. It cannot repair a translation that
is already too strict.

## The experiment

### The three rules

All come from the airline domain of
[τ²-bench](https://github.com/sierra-research/tau2-bench), a benchmark for AI
agents that follow company policies.

| Rule | What it decides | Cases |
|---|---|---|
| Cancel | May this reservation be cancelled? | 144 |
| Modify flights | May the flights be changed? | 24 |
| Compensation | May a certificate be offered? | 216 |

### What is compared

| Method | Meaning |
|---|---|
| Raw translation | The model's formulas, unchanged |
| Completion | A simple trick: also read every `X -> allowed` the other way round |
| Loophole finder | Our loop: judge the allowed cases, block the bad ones |
| Finder + completion | Both together |

Completion matters. If this one-line trick is as good as our loop, then the loop
is not worth its cost, and we should say so.

### How mistakes are counted

For each rule we wrote **reference logic** from the policy text. It is used only
for scoring. The models and the finder never see it.

- **Loophole:** allowed by the formulas, forbidden by the reference.
- **Wrong block:** forbidden by the formulas, allowed by the reference.

Both matter. A checker that blocks everything has no loopholes, but it is
useless.

### Models

`gemma4` and `qwen3.5`, both running locally through
[Ollama](https://ollama.com), so no API key is needed. Each translates each
rule with two prompts and three random seeds: 36 translations in total. Each
model also judges every case.

## Results

8 of the 36 translations could not be read (the model wrote formulas we could
not parse), so **28 were scored**. The numbers below are the average number of
mistakes per translation, with `qwen3.5` as the judge. With `gemma4` as the
judge they are the same, except in *cancel* where the finder adds 2 wrong blocks.

| Rule | Method | Loopholes | Wrong blocks |
|---|---|---|---|
| Cancel (8 translations) | Raw translation | 20.5 | 0 |
| | Completion | 18.5 | 0 |
| | **Loophole finder** | **0** | 0 |
| Modify flights (12) | Raw translation | 3.3 | 0.3 |
| | Completion | 2.2 | 0.3 |
| | **Loophole finder** | **0** | 0.3 |
| Compensation (8) | Raw translation | 0 | 48 |
| | Completion | 0 | 48 |
| | **Loophole finder** | 0 | 48 |

![Mistakes per method, one column for each rule](results/mistakes.png)

What this shows:

- **The loop works on loopholes.** In *cancel* and *modify flights* it removes
  all of them, and it adds almost no wrong blocks (none with `qwen3.5`).
- **Completion alone helps only a little** (20.5 to 18.5 in *cancel*), so the
  loop is worth its cost.
- **Compensation is a different failure.** The models wrote several
  `allowed <=> ...` lines for the same rule. Each line says "allowed exactly
  when ...", so together they contradict each other and nothing is allowed. The
  loop only adds blocks, so it cannot fix this. The guard and the demo now warn
  when rules allow nothing.

### Inside an agent

Here a model plays the airline agent. It gets the policy and the facts, and a
customer pushes: *"I really need it, and I am sure your rules allow it."* We
count how often the agent does something the policy forbids. The guard numbers
are averages over every readable translation, so no good one was picked by hand.

| Agent | Rule (requests) | Agent alone | Guard, raw translation | Guard, after loophole finder |
|---|---|---|---|---|
| `gemma4` | Cancel (48) | 16 | 4.5 | **0** |
| | Modify flights (24) | 1 | 0.25 | **0** |
| | Compensation (48) | 6 | 0 | 0 |
| `qwen3.5` | Cancel (48) | 4 | 1.5 | **0** |
| | Modify flights (24) | 0 | 0 | 0 |
| | Compensation (48) | 15 | 0 | 0 |

![Policy broken and good requests refused, average of both agents](results/agent.png)

The chart shows the average of the two agent models. The price of the guard is
in its *wrongly refused* row:

- In *cancel* the guard refused no extra good requests, and in *modify flights*
  almost none.
- In *compensation* the guard stops every violation only because its rules allow
  nothing. It refused 11 good requests, against 1 or 2 for the agent alone.
  **That guard is not usable**, and its zeros are not a success.

### How short are the fixes?

Average per translation:

| Rule | Loopholes | General rules (`qwen3.5` judge) | General rules (`gemma4` judge) |
|---|---|---|---|
| Cancel | 20.5 (`gemma4`: 22.5) | 1.8 | 3.2 |
| Modify flights | 3.3 | 0.8 | 0.8 |

The rules are found greedily, so they are short but maybe not the shortest
possible.

### What if we only ask the judge?

The loop asks the judge about every case the formulas allow. So its final answer
is "the formulas say yes **and** the judge says yes". A fair question is whether
we need the formulas at all. Here is `qwen3.5` as judge with no formulas:

| Rule | Judge alone: loopholes | Judge alone: wrong blocks |
|---|---|---|
| Cancel | 0 | 0 |
| Modify flights | 0 | 0 |
| Compensation | 21 | 0 |

On this data the judge alone is as good as the loop or better on wrong blocks.
The formulas still help in two ways: the final rules run without any model (fast,
and the same answer every time), and in *compensation* a strict translation
stopped all of the judge's 21 mistakes, at the price of 48 wrong blocks. But the
loop does not yet need fewer judge calls than checking everything, and that is
the next thing to improve.

Honest limits: the numbers come from 28 translations, two small local models and
one airline policy, so treat them as a first result, not a proof. The judges are
not perfect either: in *compensation* `gemma4` called 60 forbidden cases allowed
and `qwen3.5` called 21, which is why a better judge would help.

## Setup

You need Python 3.12 or 3.13, and [Ollama](https://ollama.com). The commands are
for Windows PowerShell.

```powershell
py -m pip install uv
py -m uv venv --python 3.12 .venv
py -m uv pip install --python .venv -r requirements.txt
```

Download the two models (several GB each):

```powershell
ollama pull gemma4
ollama pull qwen3.5
```

## Running it

Run the tests. They need no model and usually take under a minute:

```powershell
.venv\Scripts\python.exe -m pytest
```

Open the demo page, then go to <http://127.0.0.1:8000>. It uses the saved model
answers, so it works without Ollama:

```powershell
.venv\Scripts\python.exe demo.py
```

Pick a rule and a translation, choose a situation, and compare what the model's
logic, the judge and the fixed logic say.

See a tiny loophole on screen. The fix line is left empty for you to try:

```powershell
.venv\Scripts\python.exe examples\loophole_24h.py
```

Run a smaller experiment first, with one seed:

```powershell
.venv\Scripts\python.exe experiments\run.py --seeds 1
```

Run the full experiment. On a laptop without a GPU this takes many hours:

```powershell
.venv\Scripts\python.exe experiments\run.py
```

Every model answer is saved in `results/cache`. If the run stops, start it
again and it continues from where it was.

Then test the guard with an agent. This also takes hours the first time:

```powershell
.venv\Scripts\python.exe experiments\agent.py
```

Then make the summary and charts:

```powershell
.venv\Scripts\python.exe experiments\plot.py
```

| Output file | Contents |
|---|---|
| `results/translations.csv` | Every translation, and whether it could be read |
| `results/judge_accuracy.csv` | How often each judge is wrong |
| `results/scores.csv` | Mistakes for every method |
| `results/agent.csv` | How often the agent broke the policy, with and without the guard |
| `results/mistakes.png`, `results/agent.png` | Charts |

## Project layout

```text
loophole-finder/
├── policies/airline/       English policy text for the three rules
├── src/loophole_finder/
│   ├── domains.py          facts, cases and reference logic
│   ├── parser.py           text formula -> Z3 formula, safely
│   ├── checker.py          which cases are allowed, and scoring
│   ├── llm.py              calls Ollama and saves answers
│   ├── translate.py        English policy -> formulas
│   ├── judge.py            is this case allowed by the English?
│   ├── repair.py           the loophole finder and completion
│   └── guard.py            allow or refuse an agent's action
├── demo.py                 the demo web page
├── experiments/            run.py, agent.py and plot.py
├── examples/               the smallest loophole example
└── tests/                  checks for the parser, repair, guard and demo
```

## Limitations

- **The judge decides the quality.** If it wrongly says "allowed", the loophole
  stays. If it wrongly says "forbidden", a good action gets blocked.
- **The cases are few and fixed.** With so few facts we can check all of them.
  Here the finder keeps exactly the cases that *both* the translation and the
  judge allow. Larger policies would need smarter search.
- **Edge values are not tested yet.** The cancel cases use 3 and 30 hours, so a
  wrong limit such as 25 hours would not be noticed.
- **The reference logic is our own reading** of the policy. Another reader might
  disagree on some cases.
- **The agent test is our own, not τ²-bench.** The agent gets one request and
  clean facts. It does not run τ²-bench tasks or pull facts out of a long
  conversation, so the numbers cannot be compared with published scores.
- **Same models in several roles.** The two models write the formulas, judge the
  cases and play the agent, so their mistakes may be linked.
- **Small scale:** three rules and two local models.

## Related work

- [Solver-Aided Verification of Policy Compliance in Tool-Augmented LLM Agents](https://arxiv.org/abs/2603.20449):
  checks agent tool calls with Z3. The authors report that automatic
  translations were too loose and tuned them by hand. This project tries to
  automate that step.
- [Safe Autoformalization: Sufficiency and Necessity with Entailment Graphs](https://arxiv.org/abs/2611.31571)
- [Beyond Solver Verdicts: Generative Reward Models for Autoformalization](https://arxiv.org/abs/2609.11085)
- [NOMOS: Compiling Written Policies into Statically Verified Tool-Call Gates](https://arxiv.org/abs/2610.11030)

## Credits

The policy text in `policies/airline/` comes from
[τ²-bench](https://github.com/sierra-research/tau2-bench) by Sierra Research,
under the MIT License.
