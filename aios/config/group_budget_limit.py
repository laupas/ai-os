from aios.config.budget_limit import BudgetLimit


class GroupBudgetLimit(BudgetLimit):
    """A group's limit: one pool its members share, or with `per_member` the same
    limit for each member on their own."""

    per_member: bool = False
    """True: each member may spend the limit by themselves. False: all members
    together."""
