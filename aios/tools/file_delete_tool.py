from typing import Any

from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_files import SpaceFiles
from aios.tools.space_tool_base import SpaceToolBase
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class FileDeleteTool(SpaceToolBase):
    """Deletes a file, or an empty folder, in a space; a file is kept as a version.
    A person is always asked first (`SpaceAccessApprovalRule`)."""

    NAME = "file_delete"

    def __init__(self, access: SpaceAccess, files: SpaceFiles) -> None:
        super().__init__(access)
        self._files = files

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Delete a file or an empty folder in a space. The user is asked first; a "
            "deleted file is kept as a version they can restore."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "space": self.space_property(names),
                "path": {"type": "string", "description": "The file or folder in the space"},
            },
            "required": ["space", "path"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        space = self.space_of(args, context)
        path = str(args.get("path", ""))
        try:
            await self._files.delete(space.id, path)
        except SpaceFileError as exc:
            raise ToolError(str(exc)) from exc
        return f"Deleted {path} in the space {space.id}."
