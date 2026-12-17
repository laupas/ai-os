from typing import Any

from aios.storages.storage_access import StorageAccess
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_files import StorageFiles
from aios.tools.storage_tool_base import StorageToolBase
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class FileDeleteTool(StorageToolBase):
    """Deletes a file, or an empty folder, in a storage; a file is kept as a version.
    A person is always asked first (`StorageAccessApprovalRule`)."""

    NAME = "file_delete"

    def __init__(self, access: StorageAccess, files: StorageFiles) -> None:
        super().__init__(access)
        self._files = files

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Delete a file or an empty folder in a storage. The user is asked first; a "
            "deleted file is kept as a version they can restore."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "storage": self.storage_property(names),
                "path": {"type": "string", "description": "The file or folder in the storage"},
            },
            "required": ["storage", "path"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        storage = self.storage_of(args, context)
        path = str(args.get("path", ""))
        try:
            await self._files.delete(storage.id, path)
        except StorageFileError as exc:
            raise ToolError(str(exc)) from exc
        return f"Deleted {path} in the storage {storage.id}."
