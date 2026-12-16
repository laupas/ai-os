from typing import Any

from aios.storage.collection_definition import CollectionDefinition

FIELD = "name"


class DocumentNames:
    """In a collection whose documents are named by their writer (a trigger, whose
    name is its file: `CollectionDefinition.name_pattern`), agents read and give
    that name as `name`. Inside ai-os it is the document's `id`; nothing else
    differs."""

    @staticmethod
    def named(definition: CollectionDefinition) -> bool:
        return definition.name_pattern is not None

    @classmethod
    def shown(cls, definition: CollectionDefinition, document: dict[str, Any]) -> dict[str, Any]:
        """A stored document as an agent reads it."""
        if not cls.named(definition) or "id" not in document:
            return document
        rest = {k: v for k, v in document.items() if k != "id"}
        return {FIELD: document["id"], **rest}

    @classmethod
    def taken(cls, definition: CollectionDefinition, document: dict[str, Any]) -> dict[str, Any]:
        """A document an agent gave, with its `name` as the id."""
        if not cls.named(definition) or FIELD not in document:
            return document
        rest = {k: v for k, v in document.items() if k not in ("id", FIELD)}
        return {**rest, "id": str(document[FIELD])}

    @classmethod
    def key(cls, definition: CollectionDefinition, args: dict[str, Any]) -> str | None:
        """Which document a call names: its `id`, or in a named collection its `name`."""
        value = args.get(FIELD) if cls.named(definition) else None
        value = value if value is not None else args.get("id")
        return None if value is None else str(value)
