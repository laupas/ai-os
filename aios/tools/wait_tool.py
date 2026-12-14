import asyncio
from collections.abc import Awaitable, Callable
from contextlib import nullcontext
from typing import Any

from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

MAX_SECONDS = 600


class WaitTool(AiosTool):
    """Pauses the turn for a while, then lets the agent go on in the same turn: for
    giving something outside time to happen before looking again. The wait is not
    the turn's work time and its slot goes to other turns meanwhile, as with
    `run_workflow`. It lives in the running turn, so a restart of ai-os ends it."""

    NAME = "wait"

    def __init__(self, sleep: Callable[[float], Awaitable[None]] = asyncio.sleep) -> None:
        self._sleep = sleep

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            f"Wait `seconds` (1 to {MAX_SECONDS}), then continue this turn, e.g. to give a "
            "job, a deployment or a reply time before checking again. Say why in `reason`; "
            "the user sees it. For longer gaps, wait again or leave it to a trigger."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "seconds": {"type": "number", "minimum": 1, "maximum": MAX_SECONDS},
                "reason": {"type": "string", "description": "What the wait is for"},
            },
            "required": ["seconds"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        try:
            seconds = float(args.get("seconds"))  # type: ignore[arg-type]
        except (TypeError, ValueError) as exc:
            raise ToolError("`seconds` must be a number.") from exc
        if not 1 <= seconds <= MAX_SECONDS:
            raise ToolError(f"`seconds` must be between 1 and {MAX_SECONDS}.")
        async with (
            context.deadline.waiting() if context.deadline is not None else nullcontext(),
            context.slot.lend() if context.slot is not None else nullcontext(),
        ):
            await self._sleep(seconds)
        return f"Waited {seconds:g} seconds; continue."
