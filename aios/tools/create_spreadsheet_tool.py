import base64
from typing import Any

from pydantic import ValidationError

from aios.conversations.artifact_publisher import ArtifactPublisher
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.spreadsheet_error import SpreadsheetError
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.tools.aios_tool import AiosTool
from aios.tools.sheet_spec import SheetSpec
from aios.tools.spreadsheet_writer import MAX_CELLS, MAX_SHEETS, SpreadsheetWriter
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_TITLE = 200


class CreateSpreadsheetTool(AiosTool):
    """Makes an Excel workbook (.xlsx) in the turn's conversation from sheets of
    rows (`SpreadsheetWriter`, which marks it as AI-generated), and shows it
    wherever the conversation lives (`ArtifactPublisher`): a download card in the
    web console, a file on Slack, Telegram and mail, a link elsewhere."""

    NAME = "create_spreadsheet"

    def __init__(self, publisher: ArtifactPublisher, writer: SpreadsheetWriter) -> None:
        self._publisher = publisher
        self._writer = writer

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Create an Excel workbook (.xlsx) in this conversation that the user can "
            "download, e.g. a table of results, a list to work through, or a changed "
            "copy of a workbook they sent. Give each sheet its rows; a row is a list "
            "of cells. A cell is text, a number, true/false, null for empty, "
            '{"formula": "SUM(B2:B9)"} for a formula, or {"date": "2026-12-16"} for a '
            "date. Write numbers as numbers, not text, so they can be calculated. "
            "Formulas may use the workbook's own sheets only (no other files, no web "
            "functions). With `header` (the default) the first row is bold, frozen and "
            f"filterable. At most {MAX_SHEETS} sheets and {MAX_CELLS} cells. Reply with "
            "a short summary only, never the table again."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string", "description": "Short title, also the file name"},
                "sheets": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string", "description": "Sheet name"},
                            "rows": {
                                "type": "array",
                                "items": {"type": "array", "items": {}},
                                "description": "The rows, each a list of cells",
                            },
                            "header": {
                                "type": "boolean",
                                "description": "The first row names the columns (default true)",
                            },
                        },
                        "required": ["rows"],
                    },
                },
            },
            "required": ["title", "sheets"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        title = str(args.get("title") or "").strip()
        if not title or len(title) > MAX_TITLE:
            raise ToolError(f"The title must have 1 to {MAX_TITLE} characters.")
        raw = args.get("sheets")
        if not isinstance(raw, list) or not raw:
            raise ToolError("sheets must be a list with at least one sheet.")
        try:
            sheets = [SheetSpec.model_validate(s) for s in raw]
        except ValidationError as exc:
            raise ToolError(f"A sheet is not right: {exc.errors()[0]['msg']}.") from exc
        try:
            data = self._writer.write(title, sheets)
        except SpreadsheetError as exc:
            raise ToolError(f"No workbook: {exc}.") from exc
        artifact = await self._publisher.publish(
            context.conversation_id,
            context.user,
            context.binding,
            title,
            ArtifactFormat.XLSX,
            base64.b64encode(data).decode(),
        )
        ref = ConversationFiles.artifact_ref(artifact.id)
        return (
            f"Created the workbook {title!r} ({ref}); the user can download it in the conversation."
        )
