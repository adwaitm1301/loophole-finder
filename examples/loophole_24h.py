"""A tiny loophole in an airline cancellation rule.

Policy: you can cancel within 24 hours of booking, or if you fly business.
"""

from z3 import Bool, Implies, Not, Or, Solver, sat

within_24h = Bool("within_24h")
business = Bool("business")
allowed = Bool("allowed")

# Says when you can cancel, but never when you cannot.
loose_rules = [
    Implies(within_24h, allowed),
    Implies(business, allowed),
]

# TODO: add one formula here that closes the loophole.
fix = []


def find_loophole(rules):
    """Return a case the rules allow but the policy does not, or None."""
    solver = Solver()
    solver.add(rules)
    # Not recent, not business, but still allowed to cancel?
    solver.add(Not(within_24h), Not(business), allowed)
    if solver.check() == sat:
        return solver.model()
    return None


def find_wrong_blocks(rules):
    """Return the valid cases that the rules block by mistake."""
    blocked = []
    for is_recent, is_business in [(True, False), (False, True), (True, True)]:
        solver = Solver()
        solver.add(rules)
        solver.add(within_24h == is_recent, business == is_business, allowed)
        if solver.check() != sat:
            blocked.append(f"within_24h={is_recent}, business={is_business}")
    return blocked


def report(name, rules):
    print(f"--- {name} ---")
    print("loophole:", find_loophole(rules))
    print("wrongly blocked:", find_wrong_blocks(rules))


report("loose rules", loose_rules)
report("rules with your fix", loose_rules + fix)
