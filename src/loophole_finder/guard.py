"""Stand between an agent and its action: only rules and Z3, no model."""

from .checker import allowed_cases


class Guard:
    def __init__(self, rules, domain):
        cases = domain.cases()
        # There are few cases, so work them all out once.
        self.table = {tuple(c.values()): ok
                      for c, ok in zip(cases, allowed_cases(rules, domain))}
        self.domain = domain

    def allows(self, case):
        return self.table[tuple(case[name] for name in self.domain.variables)]

    def warning(self):
        """Point out rules that cannot be right."""
        if not any(self.table.values()):
            return "These rules allow nothing. Some formulas probably contradict each other."
        if all(self.table.values()):
            return "These rules allow everything. They do not restrict the agent."
        return ""
