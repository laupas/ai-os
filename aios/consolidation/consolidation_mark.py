MARK = "aios:memory-consolidation"
"""What a consolidation pass's turn is marked with: its conversation's `trigger_id`,
and with it the name its usage is recorded under on the Usage page. The colon keeps it
apart from every trigger, whose names are only letters, digits and dashes: a trigger
called `memory-consolidation` must not have its tools refused or its runs swept."""

AGENT = "memory"
"""The fixed agent that reads the conversations and proposes the changes."""
