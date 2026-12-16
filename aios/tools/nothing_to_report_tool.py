from typing import Any

from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.triggers.quiet_verdicts import QuietVerdicts

MAX_SUMMARY = 500


class NothingToReportTool(AiosTool):
    """Ends a quiet trigger run without a message: the explicit "all is well" of a
    trigger that only reports when something needs attention. Whether a run stays
    quiet is decided by this call alone, never by what the reply says. Every agent
    has it; anywhere but a quiet run it is refused."""

    NAME = "nothing_to_report"

    def __init__(self, verdicts: QuietVerdicts) -> None:
        self._verdicts = verdicts

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Only in a trigger run that asks for it: says that nothing needs the user's "
            "attention, so no message is sent and the run leaves no conversation. Give a "
            "one-line `summary` of what you checked; it is kept in the trigger's history. "
            "Then end your turn. When something does need attention, do not call it: "
            "your reply is then sent to the user."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {"summary": {"type": "string", "maxLength": MAX_SUMMARY}},
            "required": ["summary"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        summary = str(args.get("summary", ""))[:MAX_SUMMARY]
        if not self._verdicts.record(context.conversation_id, summary):
            raise ToolError(
                "This is not a trigger run that may stay quiet: answer the user instead."
            )
        return "Noted: nothing will be sent. End your turn now, without a further message."
