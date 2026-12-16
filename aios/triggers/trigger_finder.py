from aios.entities.triggers.trigger import Trigger
from aios.storage.collection import Collection


class TriggerFinder:
    """A trigger by its id, or by an id it had before (`Trigger.aliases`): for what
    may still carry an old one, a webhook's URL or recorded usage. A trigger that
    has the id now always wins over one that had it."""

    def __init__(self, triggers: Collection[Trigger]) -> None:
        self._triggers = triggers

    def find(self, trigger_id: str) -> Trigger | None:
        current = self._triggers.get(trigger_id)
        if current is not None:
            return current
        return next((t for t in self._triggers.all() if trigger_id in t.aliases), None)
