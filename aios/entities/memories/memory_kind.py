from enum import StrEnum


class MemoryKind(StrEnum):
    PREFERENCE = "preference"
    """Stable facts about the user (location, tone, signoff). In every turn's main prompt."""

    PERSON = "person"
    TOPIC = "topic"
    """Something other than a person that is recalled by name: a house, a plan, a
    pipeline of triggers."""

    NOTE = "note"
    """Anything else the user asked to remember, like a journal entry."""

    @classmethod
    def _missing_(cls, value: object) -> "MemoryKind | None":
        # Memories saved before the rename still say "project".
        return cls.TOPIC if value == "project" else None
