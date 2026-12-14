"""Ask Z3 what a set of rules allows."""

import z3

from .parser import make_variables, parse


def allowed_cases(rules, domain):
    """For every case, True if the rules leave room for `allowed`."""
    names = make_variables(domain)
    solver = z3.Solver()
    solver.add(rules)
    solver.add(names["allowed"])
    results = []
    for case in domain.cases():
        facts = [names[key] == value for key, value in case.items()]
        results.append(solver.check(*facts) == z3.sat)
    return results


def gold_cases(domain):
    return allowed_cases([parse(domain.gold, domain)], domain)


def score(predicted, gold):
    """Count both kinds of mistakes."""
    return {
        "loopholes": sum(p and not g for p, g in zip(predicted, gold)),
        "wrong_blocks": sum(g and not p for p, g in zip(predicted, gold)),
    }
