from typing import Any

from aios.spaces.readable_artifacts import ReadableArtifacts
from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_author import SpaceAuthor
from aios.spaces.space_file_error import SpaceFileError
from aios.spaces.space_files import SpaceFiles
from aios.spaces.space_links import SpaceLinks
from aios.tools.space_tool_base import SpaceToolBase
from aios.tools.space_write_content import SpaceWriteContent
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_CONTENT = 2_000_000


class FileWriteTool(SpaceToolBase):
    """Saves a file in a space: text the agent writes, or an artifact of a
    conversation the user may read. A file there already is kept as a version.
    Marked as AI-generated (`SpaceWriteContent`), and recorded as saved for the
    turn's user from its conversation."""

    NAME = "file_write"

    def __init__(
        self,
        access: SpaceAccess,
        files: SpaceFiles,
        artifacts: ReadableArtifacts,
        content: SpaceWriteContent,
        links: SpaceLinks,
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
        kinds = ", ".join(SpaceWriteContent.kinds())
        return (
            "Save a file in a space for people to keep: a report, notes, a table. Give "
            f"`content` for a text file ({kinds}), or `from` with an aios:artifact/<id> "
            "to keep an artifact or picture of this conversation there. Saving over a "
            "file keeps the old one as a version. Folders in `path` are made as needed."
        )

    def schema(self, names: list[str]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "space": self.space_property(names),
                "path": {
                    "type": "string",
                    "description": "Where in the space, e.g. reports/2026-12 review.md",
                },
                "content": {"type": "string", "description": "The text of the file"},
                "from": {
                    "type": "string",
                    "description": "Instead of content: aios:artifact/<id> to save",
                },
            },
            "required": ["space", "path"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        space = self.space_of(args, context)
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
            path = SpaceWriteContent.path_for(path, artifact)
            data = self._content.artifact(artifact)
            ai_generated = not artifact.from_person
        else:
            text = str(content)
            if len(text) > MAX_CONTENT:
                raise ToolError(f"The content is longer than {MAX_CONTENT} characters.")
            found = self._content.text(path, text)
            if found is None:
                kinds = ", ".join(SpaceWriteContent.kinds())
                raise ToolError(f"Text is saved as one of {kinds}: end the path with one.")
            data = found
        try:
            entry = await self._files.write(
                space.id,
                path,
                data,
                SpaceAuthor(
                    user_id=context.user.id,
                    conversation_id=context.conversation_id,
                    ai_generated=ai_generated,
                ),
            )
        except SpaceFileError as exc:
            raise ToolError(str(exc)) from exc
        link = self._links.of(space.id, entry.path)
        where = f" People open it at {link}" if link else ""
        return f"Saved {entry.path} in the space {space.id} ({entry.size} bytes).{where}"
