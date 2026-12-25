"""Close the loopholes, and the simple baseline the finder must beat."""

import z3

from .checker import allowed_cases
from .parser import make_variables


def matches(case, facts):
    return all(case[name] == value for name, value in facts.items())


def generalize(loopholes, open_cases, is_allowed):
    """Turn many loopholes into a few short patterns.

    Drop a fact from a loophole if every open case that fits the remaining
    facts is still forbidden. So no case the judge allows gets blocked.
    """
    patterns = []
    for case in loopholes:
        if any(matches(case, facts) for facts in patterns):
            continue
        facts = dict(case)
        for name in case:
            shorter = {k: v for k, v in facts.items() if k != name}
            if not any(is_allowed(c) for c in open_cases if matches(c, shorter)):
                facts = shorter
        patterns.append(facts)
    return patterns


def repair(rules, domain, is_allowed):
    """Return the rules plus blocking rules, and the patterns they block."""
    names = make_variables(domain)
    open_cases = [c for c, is_open in zip(domain.cases(), allowed_cases(rules, domain)) if is_open]
    loopholes = [c for c in open_cases if not is_allowed(c)]
    patterns = generalize(loopholes, open_cases, is_allowed)
    blocks = [
        z3.Implies(z3.And(*[names[k] == v for k, v in facts.items()]), z3.Not(names["allowed"]))
        for facts in patterns
    ]
    return list(rules) + blocks, patterns


def complete(rules, domain):
    """Baseline: read every `X -> allowed` as `allowed <-> (X1 or X2 or ...)`."""
    allowed = make_variables(domain)["allowed"]
    reasons = [r.arg(0) for r in rules if z3.is_implies(r) and r.arg(1).eq(allowed)]
    if not reasons:
        return list(rules)
    return list(rules) + [z3.Implies(allowed, z3.Or(*reasons))]
