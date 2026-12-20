from enum import StrEnum


class AllowScope(StrEnum):
    """How far an "allow from now on" reaches. Every scope is bound to one agent."""

    EXACT = "exact"
    """The same tool with the same arguments."""
    PATTERN = "pattern"
    """The same tool with the same values for the chosen arguments (e.g. the recipient)."""
    TOOL = "tool"
    """The tool, whatever its arguments."""
