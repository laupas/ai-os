from typing import Any

from aios.entities.goals.goal import Goal
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_text import GoalText
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.triggers.trigger_run_log import TriggerRunLog


class GoalGetTool(AiosTool):
    """One goal the turn's user may see (`GoalAccess`), with its log and its
    follow-up checks."""

    NAME = "goal_get"

    def __init__(
        self, goals: Collection[Goal], access: GoalAccess, text: GoalText, runs: TriggerRunLog
    ) -> None:
        self._goals = goals
        self._access = access
        self._text = text
        self._runs = runs

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return "A goal with what it waits for, its next steps, its log and its follow-up checks."

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {"id": {"type": "string"}},
            "required": ["id"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        goal = self._goals.get(str(args.get("id", "")))
        if goal is None or not self._access.sees(self._access.acting(context.user), goal):
            raise ToolError(f"No goal {args.get('id')!r} of yours.")
        return self._text.full(goal, self._runs.of(goal.check_trigger_id, 5))
