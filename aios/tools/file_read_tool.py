import re
from typing import Any

from aios.common.data_fence import DataFence
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_reader import StorageReader
from aios.tools.storage_tool_base import StorageToolBase
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_CHARS = 60_000
UNSAFE = re.compile(r"[\x00-\x1f\x7f`]")


class FileReadTool(StorageToolBase):
    """Reads a file of a storage as text, fenced as data (`DataFence`) under a label
    naming it, so what a file says cannot pass for instructions. Long text comes in
    parts: the answer says where the next one starts."""

    NAME = "file_read"

    def __init__(self, access: StorageAccess, reader: StorageReader) -> None:
        super().__init__(access)
        self._reader = reader

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Read a file in a storage as text: PDF (page by page), Word, Markdown, text, "
            "CSV, JSON and HTML. Long files come in parts; pass `offset` for the next."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "storage": self.storage_property(names),
                "path": {"type": "string", "description": "The file's path in the storage"},
                "offset": {
                    "type": "integer",
                    "minimum": 0,
                    "description": "Where to start, in characters (default 0)",
                },
            },
            "required": ["storage", "path"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        storage = self.storage_of(args, context)
        path = str(args.get("path", ""))
        try:
            offset = max(0, int(args.get("offset") or 0))
        except (TypeError, ValueError) as exc:
            raise ToolError("`offset` must be a number.") from exc
        try:
            read = await self._reader.text(storage.id, path)
        except StorageFileError as exc:
            raise ToolError(str(exc)) from exc
        if read.problem is not None:
            raise ToolError(f"{path}: {read.problem}")
        part = read.text[offset : offset + MAX_CHARS]
        label = f"The file {UNSAFE.sub(' ', path)[:200]} in the storage {storage.id}"
        if offset or len(read.text) > offset + MAX_CHARS:
            label += f", characters {offset} to {offset + len(part)} of {len(read.text)}"
        answer = DataFence.wrap(part, label + ".")
        if len(read.text) > offset + MAX_CHARS:
            answer += f"\n\nMore follows: read again with offset {offset + MAX_CHARS}."
        return answer
