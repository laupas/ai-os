import re
from collections.abc import Collection

from aios.entities.triggers.trigger import Trigger


class TriggerName:
    """A trigger's name (its id, `Trigger.NAME`) from free text: lower case, every
    run of other characters a `-`. "Morning brief" is `morning-brief`."""

    FALLBACK = "trigger"

    @classmethod
    def of(cls, text: str) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", text.casefold()).strip("-")[:64].strip("-")
        return slug or cls.FALLBACK

    @classmethod
    def unused(cls, text: str, taken: Collection[str]) -> str:
        """`of(text)`, with `-2`, `-3`, ... when that is taken."""
        base = cls.of(text)
        if base not in taken:
            return base
        n = 2
        while True:
            suffix = f"-{n}"
            name = base[: 64 - len(suffix)].rstrip("-") + suffix
            if name not in taken:
                return name
            n += 1

    @staticmethod
    def valid(name: str) -> bool:
        return bool(Trigger.NAME.match(name))
