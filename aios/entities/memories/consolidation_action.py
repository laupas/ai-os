from enum import StrEnum


class ConsolidationAction(StrEnum):
    """What a memory consolidation pass proposes to do."""

    ADD = "add"
    """Keep something new from the conversations."""
    MERGE = "merge"
    """Fold several memories into the first, the others going; or, with one, correct
    its text."""
    REMOVE = "remove"
    """Drop a memory that is outdated or contradicted."""
