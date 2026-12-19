from typing import Any

from aios.store.name_list_merge import NameListMerge
from aios.store.store_merge_result import StoreMergeResult
from aios.store.text_merge import TextMerge

MISSING = object()
"""A field one side does not have."""
CONFLICT = object()


class StoreMerge:
    """Brings an item to its source's new version while keeping what was changed
    here, field by field against the version both started from (`base`): a field
    only one side changed takes that side's value; one both changed alike is fine;
    text both changed is merged line by line; a list of names both changed is merged
    as a set (`NameListMerge`), so an order changed here is no conflict; a mapping
    both changed (an agent's connectors) is merged key by key by the same rules;
    anything else is a conflict, and `document` then holds the local value. `kept`
    fields are always the local ones."""

    def __init__(self, text: TextMerge, names: NameListMerge | None = None) -> None:
        self._text = text
        self._names = names or NameListMerge()

    def merge(
        self,
        base: dict[str, Any],
        local: dict[str, Any],
        new: dict[str, Any],
        kept: frozenset[str] = frozenset(),
    ) -> StoreMergeResult:
        document: dict[str, Any] = {}
        conflicts: list[str] = []
        for key in dict.fromkeys([*local, *new, *base]):
            mine, theirs, before = (
                local.get(key, MISSING),
                new.get(key, MISSING),
                base.get(key, MISSING),
            )
            value = self._field(before, mine, theirs) if key not in kept else mine
            if value is CONFLICT:
                conflicts.append(key)
                value = mine
            if value is not MISSING:
                document[key] = value
        return StoreMergeResult(document=document, conflicts=conflicts)

    def _field(self, before: Any, mine: Any, theirs: Any) -> Any:
        """The merged value, or `CONFLICT`."""
        if mine == theirs or theirs == before:
            return mine
        if mine == before:
            return theirs
        if isinstance(mine, str) and isinstance(theirs, str):
            text = self._text.merge(before if isinstance(before, str) else "", mine, theirs)
            return CONFLICT if text is None else text
        if isinstance(mine, list) and isinstance(theirs, list):
            names = self._names.merge(before if before is not MISSING else [], mine, theirs)
            return CONFLICT if names is None else names
        if isinstance(mine, dict) and isinstance(theirs, dict):
            return self._mapping(before if isinstance(before, dict) else {}, mine, theirs)
        return CONFLICT

    def _mapping(self, before: dict, mine: dict, theirs: dict) -> Any:
        """Two changes to a mapping, key by key; `CONFLICT` if any key clashes."""
        merged: dict[str, Any] = {}
        for key in dict.fromkeys([*mine, *theirs, *before]):
            value = self._field(
                before.get(key, MISSING), mine.get(key, MISSING), theirs.get(key, MISSING)
            )
            if value is CONFLICT:
                return CONFLICT
            if value is not MISSING:
                merged[key] = value
        return merged
