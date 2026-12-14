"""Close the loopholes, and the simple baseline the finder must beat."""

import z3

from .checker import allowed_cases
from .parser import make_variables


def find_loopholes(rules, domain, is_allowed):
    """Cases the rules allow but the judge does not. `is_allowed` is the judge."""
    pairs = zip(domain.cases(), allowed_cases(rules, domain))
    return [case for case, is_open in pairs if is_open and not is_allowed(case)]


def repair(rules, domain, is_allowed):
    """Return the rules plus one blocking rule for each loophole."""
    names = make_variables(domain)
    loopholes = find_loopholes(rules, domain, is_allowed)
    blocks = [
        z3.Implies(z3.And(*[names[k] == v for k, v in case.items()]), z3.Not(names["allowed"]))
        for case in loopholes
    ]
    return list(rules) + blocks, loopholes


def complete(rules, domain):
    """Baseline: read every `X -> allowed` as `allowed <-> (X1 or X2 or ...)`."""
    allowed = make_variables(domain)["allowed"]
    reasons = [r.arg(0) for r in rules if z3.is_implies(r) and r.arg(1).eq(allowed)]
    if not reasons:
        return list(rules)
    return list(rules) + [z3.Implies(allowed, z3.Or(*reasons))]
