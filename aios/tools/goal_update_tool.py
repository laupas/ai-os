from typing import Any

from pydantic import ValidationError

from aios.entities.agents.agent import Agent
from aios.entities.goals.goal import Goal
from aios.entities.goals.goal_state import GoalState
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_book import GoalBook
from aios.goals.goal_change import GoalChange
from aios.goals.goal_text import GoalText
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.goal_create_tool import WAIT_SCHEMA
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

FIELDS = ("title", "done_when", "due_on", "state", "next_steps", "waiting_on", "agent", "note")


class GoalUpdateTool(AiosTool):
    """Changes a goal the turn's user may change (`GoalAccess`), with a log line
    linking this conversation. Ending it (done, dropped) is asked of the turn's
    user first (`GoalApprovalRule`)."""

    NAME = "goal_update"

    def __init__(
        self,
        goals: Collection[Goal],
        book: GoalBook,
        access: GoalAccess,
        text: GoalText,
        agents: Collection[Agent],
    ) -> None:
        self._goals = goals
        self._book = book
        self._access = access
        self._text = text
        self._agents = agents

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Record progress on a goal: `note` (what happened, for its log), `state` "
            f"({', '.join(s.value for s in GoalState)}), `next_steps` (replaces them), "
            "`waiting_on` (who or what, and when it is expected: ai-os checks on it by "
            "itself once that passes; null when it no longer waits), `due_on`, `title`, "
            "`done_when`, `agent`. Only the fields given change. This conversation is "
            "linked in the log and, if it belongs to no goal yet, becomes part of this one."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "id": {"type": "string"},
                "note": {"type": "string"},
                "state": {"type": "string", "enum": [s.value for s in GoalState]},
                "next_steps": {"type": "array", "items": {"type": "string"}},
                "waiting_on": {"anyOf": [WAIT_SCHEMA, {"type": "null"}]},
                "due_on": {"type": ["string", "null"], "description": "YYYY-MM-DD"},
                "title": {"type": "string"},
                "done_when": {"type": "string"},
                "agent": {"type": ["string", "null"]},
            },
            "required": ["id"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        goal = self._goals.get(str(args.get("id", "")))
        if goal is None or not self._access.changes(self._access.acting(context.user), goal):
            raise ToolError(f"No goal {args.get('id')!r} that you may change.")
        try:
            change = GoalChange.model_validate({k: args[k] for k in FIELDS if k in args})
        except ValidationError as exc:
            raise ToolError(f"Not a valid change: {exc.errors()[0]['msg']}") from exc
        if change.agent is not None and self._agents.get(change.agent) is None:
            raise ToolError(f"There is no agent {change.agent!r}.")
        actor = GoalActor(
            author=context.user.id, agent=context.agent, conversation_id=context.conversation_id
        )
        updated = await self._book.change(goal.id, change, actor)
        if updated is None:
            raise ToolError(f"The goal {goal.id} is gone.")
        return "Updated. " + self._text.line(updated)
