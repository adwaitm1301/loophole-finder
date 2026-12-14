# loophole-finder

Finding and fixing loopholes in LLM-written policy logic, using the Z3 solver.

**Status:** first version of the loop is written. Experiments are running; no results yet.

## The problem

An AI agent that must follow a company policy can be guarded by a solver: the
policy is written as logic, and every action is checked with Z3 before it runs.

LLM translations of a policy into logic often come out **too loose**. For the
rule "cancellation is allowed within 24 hours", a translation may say
`within_24h → allowed` and forget that, with no other reason, a late
cancellation is **not** allowed.

## The idea

1. Ask Z3 for cases that the formal policy **allows**.
2. Ask a judge whether the English policy allows each case.
3. Where they disagree, tighten the logic and repeat.

Z3 cannot read English, so the judge is an LLM. We measure the judge's accuracy
against hand-labelled cases.

## Evaluation

- Airline domain of [τ²-bench](https://github.com/sierra-research/tau2-bench).
- Demo on university academic rules ("can I drop this course?").
- Baselines include simply turning every `→` into `↔`.

## Plan

| Week | Dates (2026–27) | Work |
|---|---|---|
| 1 | Dec 20–26 | Setup, first Z3 program, reproduce the 24h loophole |
| 2 | Dec 27–Jan 2 | Cancellation rules in Z3, written by hand, with tests |
| 3 | Jan 3–9 | Checker: facts in, allow or block out, with the reason |
| 4 | Jan 10–16 | LLM translates the policy; compare with hand rules |
| 5 | Jan 17–23 | Finder: Z3 lists allowed cases, including edge values |
| 6 | Jan 24–30 | LLM judge; hand-label about 100 cases |
| 7 | Jan 31–Feb 6 | Repair loop, first chart (**milestone A**) |
| 8 | Feb 7–13 | Extend to the whole airline policy |
| 9 | Feb 14–20 | Baselines; count loopholes and wrong blocks |
| 10 | Feb 21–27 | Run a τ²-bench agent on a few tasks; measure cost |
| 11–12 | Feb 28–Mar 13 | Put the checker inside the agent |
| 13 | Mar 14–20 | Full experiments |
| 14 | Mar 21–27 | Analysis, charts, ablations |
| 15 | Mar 28–Apr 3 | Academic-rules demo |
| 16 | Apr 4–10 | Short report (**milestone B**) |

## Setup

Needs Python 3.12 or 3.13 (required by τ²-bench). On Windows PowerShell:

```powershell
py -m pip install uv
py -m uv venv --python 3.12 .venv
py -m uv pip install --python .venv -r requirements.txt
```

## Run

Needs [Ollama](https://ollama.com) with the `gemma4` and `qwen3.5` models.

```powershell
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe experiments\run.py
.venv\Scripts\python.exe experiments\plot.py
```

## Papers

- [Solver-Aided Verification of Policy Compliance in Tool-Augmented LLM Agents](https://arxiv.org/abs/2603.20449)
- [Safe Autoformalization: Sufficiency and Necessity with Entailment Graphs](https://arxiv.org/abs/2611.31571)
- [Beyond Solver Verdicts: Generative Reward Models for Autoformalization](https://arxiv.org/abs/2609.11085)
- [NOMOS: Compiling Written Policies into Statically Verified Tool-Call Gates](https://arxiv.org/abs/2610.11030)
