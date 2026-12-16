class ConsolidationRefused(ValueError):
    """A decision on a proposed change that cannot be carried out: it was decided
    already, a memory it touches changed since, or its kept version is gone."""
