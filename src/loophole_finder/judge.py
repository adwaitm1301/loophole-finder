"""Ask a model whether the English policy allows one concrete case."""

import json


def judge(llm, domain, case):
    """True if the model says the action is allowed. Unclear answers count as no."""
    prompt = f"""You are a strict policy auditor. Use only the policy text.

POLICY:
{domain.policy}
QUESTION: may the agent {domain.action} in the situation below?
Answer as JSON: {{"reason": "one sentence", "verdict": "ALLOWED" or "FORBIDDEN"}}

SITUATION:
{domain.describe(case)}"""
    try:
        answer = json.loads(llm.ask([{"role": "user", "content": prompt}]))
        return str(answer["verdict"]).upper() == "ALLOWED"
    except (KeyError, TypeError, json.JSONDecodeError):
        return False
