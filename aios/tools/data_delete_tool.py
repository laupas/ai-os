from typing import Any

from aios.tools.aios_tool import AiosTool
from aios.tools.collection_access_guard import CollectionAccessGuard
from aios.tools.document_names import DocumentNames
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class DataDeleteTool(AiosTool):
    """Deletes a document. Approval is asked by `DataAccessApprovalRule`."""

    NAME = "data_delete"

    def __init__(self, guard: CollectionAccessGuard) -> None:
        self._guard = guard

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return "Delete one document of a collection by `id`; a trigger by its `name`."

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
        collection = self._guard.writable(str(args["collection"]))
        key = DocumentNames.key(collection.definition, args)
        if key is None:
            raise ToolError("Say which document: its `id` (a trigger: its `name`).")
        doc_id = key
        if self._guard.get_visible(collection, doc_id, context.user) is None:
            raise ToolError(f"No document {doc_id!r} in {collection.name}.")
        await collection.delete(doc_id)
        return f"Deleted {collection.name}/{doc_id}."
