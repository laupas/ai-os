from typing import Any


class NameListMerge:
    """Merges two changes to a list of names (an agent's tools, skills, connector
    tools, who it is available to) as a set: what the new version added is added,
    what it took out is taken out, and the local list keeps its order and its own
    additions. None when the value is not a list of names on every side."""

    def merge(self, before: Any, mine: Any, theirs: Any) -> list[str] | None:
        if not all(self._names(v) for v in (before, mine, theirs)):
            return None
        added = [n for n in theirs if n not in before]
        removed = {n for n in before if n not in theirs}
        merged = [n for n in mine if n not in removed]
        return merged + [n for n in added if n not in merged]

    @staticmethod
    def _names(value: Any) -> bool:
        return isinstance(value, list) and all(isinstance(n, str) for n in value)
