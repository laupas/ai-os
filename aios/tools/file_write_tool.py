from typing import Any

from aios.storages.readable_artifacts import ReadableArtifacts
from aios.storages.storage_access import StorageAccess
from aios.storages.storage_author import StorageAuthor
from aios.storages.storage_file_error import StorageFileError
from aios.storages.storage_files import StorageFiles
from aios.storages.storage_links import StorageLinks
from aios.tools.storage_tool_base import StorageToolBase
from aios.tools.storage_write_content import StorageWriteContent
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_CONTENT = 2_000_000


class FileWriteTool(StorageToolBase):
    """Saves a file in a storage: text the agent writes, or an artifact of a
    conversation the user may read. A file there already is kept as a version.
    Marked as AI-generated (`StorageWriteContent`), and recorded as saved for the
    turn's user from its conversation."""

    NAME = "file_write"

    def __init__(
        self,
        access: StorageAccess,
        files: StorageFiles,
        artifacts: ReadableArtifacts,
        content: StorageWriteContent,
        links: StorageLinks,
    ) -> None:
        super().__init__(access)
        self._files = files
        self._artifacts = artifacts
        self._content = content
        self._links = links

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        kinds = ", ".join(StorageWriteContent.kinds())
        return (
            "Save a file in a storage for people to keep: a report, notes, a table. Give "
            f"`content` for a text file ({kinds}), or `from` with an aios:artifact/<id> "
            "to keep an artifact or picture of this conversation there. Saving over a "
            "file keeps the old one as a version. Folders in `path` are made as needed."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "storage": self.storage_property(names),
                "path": {
                    "type": "string",
                    "description": "Where in the storage, e.g. reports/2026-12 review.md",
                },
                "content": {"type": "string", "description": "The text of the file"},
                "from": {
                    "type": "string",
                    "description": "Instead of content: aios:artifact/<id> to save",
                },
            },
            "required": ["storage", "path"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        storage = self.storage_of(args, context)
        path = str(args.get("path", "")).strip()
        source = str(args.get("from") or "").strip()
        content = args.get("content")
        if bool(source) == (content is not None):
            raise ToolError("Give either `content` or `from`, not both.")
        ai_generated = True
        if source:
            artifact = await self._artifacts.get(source, context.user)
            if artifact is None:
                raise ToolError(f"{source} is no artifact {context.user.name} may open.")
            path = StorageWriteContent.path_for(path, artifact)
            data = self._content.artifact(artifact)
            ai_generated = not artifact.from_person
        else:
            text = str(content)
            if len(text) > MAX_CONTENT:
                raise ToolError(f"The content is longer than {MAX_CONTENT} characters.")
            found = self._content.text(path, text)
            if found is None:
                kinds = ", ".join(StorageWriteContent.kinds())
                raise ToolError(f"Text is saved as one of {kinds}: end the path with one.")
            data = found
        try:
            entry = await self._files.write(
                storage.id,
                path,
                data,
                StorageAuthor(
                    user_id=context.user.id,
                    conversation_id=context.conversation_id,
                    ai_generated=ai_generated,
                ),
            )
        except StorageFileError as exc:
            raise ToolError(str(exc)) from exc
        link = self._links.of(storage.id, entry.path)
        where = f" People open it at {link}" if link else ""
        return f"Saved {entry.path} in the storage {storage.id} ({entry.size} bytes).{where}"
