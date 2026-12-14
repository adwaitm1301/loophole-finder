"""Ask a model to turn English policy text into formulas."""

import json

from .parser import BadFormula, parse

STYLES = {
    "plain": "Write the rules of this policy as logic formulas.",
    "strict": "Write the rules of this policy as logic formulas. Be careful: the formulas must "
              "block every action the policy does not allow, not only describe the allowed ones.",
}

SYNTAX = """Write each formula using only: and, or, not, Implies(a, b), ==, !=, <=, >=, <, >.
Put text values in single quotes."""


def build_prompt(domain, style):
    variables = "\n".join(f"- {name}: {var.meaning}" for name, var in domain.variables.items())
    return f"""POLICY:
{domain.policy}
{STYLES[style]}
The variable `allowed` means: the agent may {domain.action}.

Variables:
{variables}
- allowed

{SYNTAX}
Answer as JSON: {{"formulas": ["...", "..."]}}"""


def translate(llm, domain, style, seed):
    """Return (formula texts, error). One retry if the answer cannot be read."""
    messages = [{"role": "user", "content": build_prompt(domain, style)}]
    for _ in range(2):
        answer = llm.ask(messages, temperature=0.7, seed=seed)
        try:
            texts = json.loads(answer)["formulas"]
            for text in texts:
                parse(text, domain)
            if texts:
                return texts, None
            error = "no formulas"
        except (BadFormula, KeyError, TypeError, AttributeError, json.JSONDecodeError) as problem:
            error = str(problem)
        messages += [{"role": "assistant", "content": answer},
                     {"role": "user", "content": f"{error}\n{SYNTAX}\nSend the corrected JSON."}]
    return [], error
