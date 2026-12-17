from typing import Any

from aios.knowledge.glob_pattern import GlobPattern
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_files import StorageFiles
from aios.tools.storage_tool_base import StorageToolBase
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_ENTRIES = 500


class FileListTool(StorageToolBase):
    """Lists the files and folders of a storage, or of a folder in it."""

    NAME = "file_list"

    def __init__(self, access: StorageAccess, files: StorageFiles) -> None:
        super().__init__(access)
        self._files = files

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "List the files and folders in a storage (or a folder in it), with size, "
            "date and who saved each."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "storage": self.storage_property(names),
                "folder": {
                    "type": "string",
                    "description": "A folder in the storage; empty: the top",
                },
                "pattern": {
                    "type": "string",
                    "description": (
                        "Only paths matching this glob, e.g. **/*.pdf (searches all folders)"
                    ),
                },
            },
            "required": ["storage"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        storage = self.storage_of(args, context)
        pattern = str(args.get("pattern") or "").strip()
        try:
            entries = await self._files.list(
                storage.id, str(args.get("folder") or ""), recursive=bool(pattern)
            )
        except StorageFileError as exc:
            raise ToolError(str(exc)) from exc
        if pattern:
            glob = GlobPattern(pattern)
            entries = [e for e in entries if not e.folder and glob.matches(e.path)]
        if not entries:
            return f"Nothing in {storage.id} there."
        lines = []
        for entry in entries[:MAX_ENTRIES]:
            if entry.folder:
                lines.append(f"{entry.path}/")
                continue
            facts = [f"{entry.size} bytes", entry.updated_at.strftime("%Y-%m-%d %H:%M")]
            if entry.ai_generated:
                facts.append("AI-generated")
            if entry.updated_by:
                facts.append(
                    f"for {entry.updated_by}" if entry.ai_generated else f"by {entry.updated_by}"
                )
            lines.append(f"{entry.path} ({', '.join(facts)})")
        more = len(entries) - MAX_ENTRIES
        if more > 0:
            lines.append(f"... and {more} more: narrow it with folder or pattern.")
        return "\n".join(lines)
