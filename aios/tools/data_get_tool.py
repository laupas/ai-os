import json
from typing import Any

from aios.tools.aios_tool import AiosTool
from aios.tools.collection_access_guard import CollectionAccessGuard
from aios.tools.document_names import DocumentNames
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class DataGetTool(AiosTool):
    def __init__(self, guard: CollectionAccessGuard) -> None:
        self._guard = guard

    @property
    def name(self) -> str:
        return "data_get"

    @property
    def description(self) -> str:
        return (
            "Read one document of a collection by `id`; a trigger by its `name`, which "
            "is how triggers are named."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "collection": {"type": "string"},
                "id": {"type": "string"},
                "name": {"type": "string", "description": "Instead of `id` for triggers"},
            },
            "required": ["collection"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        collection = self._guard.readable(str(args["collection"]))
        key = DocumentNames.key(collection.definition, args)
        if key is None:
            raise ToolError("Say which document: its `id` (a trigger: its `name`).")
        item = self._guard.get_visible(collection, key, context.user)
        if item is None:
            raise ToolError(f"No document {key!r} in {collection.name}.")
        return json.dumps(
            DocumentNames.shown(collection.definition, item.model_dump(mode="json")),
            ensure_ascii=False,
        )
