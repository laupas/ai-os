import base64
from pathlib import PurePosixPath

from aios.conversations.artifact_publisher import ArtifactPublisher
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.spreadsheet_error import SpreadsheetError
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.script_workbook import ScriptWorkbook
from aios.tools.tool_context import ToolContext

MAX_FILE = 20 * 1024**2
FORMATS = {".xlsx": ArtifactFormat.XLSX, ".md": ArtifactFormat.MARKDOWN}
"""What a script may hand back from `/out`, and as what."""


class ScriptOutputs:
    """Hands the files a `run_python` script wrote to `/out` to the user, as
    artifacts of the conversation (`ArtifactPublisher`), after the same checks as
    the tools that write them: a workbook through `ScriptWorkbook`, markdown marked
    by `AiContentMark`. Any other file is left out, and said so."""

    def __init__(
        self, publisher: ArtifactPublisher, workbook: ScriptWorkbook, mark: AiContentMark
    ) -> None:
        self._publisher = publisher
        self._workbook = workbook
        self._mark = mark

    async def publish(self, files: dict[str, bytes], context: ToolContext) -> list[str]:
        """A line per file: its reference, or why it was left out."""
        lines: list[str] = []
        for name, data in files.items():
            path = PurePosixPath(name)
            format = FORMATS.get(path.suffix.lower())
            title = path.stem.strip() or "result"
            if format is None:
                lines.append(f"{name}: left out (only .xlsx and .md are handed out)")
                continue
            if len(data) > MAX_FILE:
                lines.append(f"{name}: left out (larger than {MAX_FILE // 1024**2} MB)")
                continue
            try:
                content = self._content(format, data, title)
            except (SpreadsheetError, UnicodeDecodeError) as exc:
                lines.append(f"{name}: left out ({exc})")
                continue
            artifact = await self._publisher.publish(
                context.conversation_id, context.user, context.binding, title, format, content
            )
            lines.append(f"{name}: {ConversationFiles.artifact_ref(artifact.id)}")
        return lines

    def _content(self, format: ArtifactFormat, data: bytes, title: str) -> str:
        if format is ArtifactFormat.XLSX:
            return base64.b64encode(self._workbook.clean(data, title)).decode()
        return self._mark.mark(format, data.decode("utf-8"))
