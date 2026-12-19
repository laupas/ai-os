from typing import Any

from aios.entities.goals.goal import Goal
from aios.entities.goals.goal_state import GoalState
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_text import GoalText
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext

MAX_RESULTS = 50


class GoalListTool(AiosTool):
    """Lists the goals the turn's user may see (`GoalAccess`)."""

    NAME = "goal_list"

    def __init__(self, goals: Collection[Goal], access: GoalAccess, text: GoalText) -> None:
        self._goals = goals
        self._access = access
        self._text = text

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "List the user's goals (their own and their teams'), open ones unless "
            "`include_ended`. `state` keeps one state; `query` keeps goals whose title "
            "contains all its words."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "state": {"type": "string", "enum": [s.value for s in GoalState]},
                "query": {"type": "string"},
                "include_ended": {"type": "boolean"},
            },
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        actor = self._access.acting(context.user)
        state = args.get("state")
        ended = bool(args.get("include_ended")) or state in (GoalState.DONE, GoalState.DROPPED)
        words = str(args.get("query") or "").casefold().split()
        found = [
            g
            for g in self._goals.filter(lambda g: self._access.sees(actor, g))
            if (ended or not g.state.ended)
            and (state is None or g.state == state)
            and all(w in g.title.casefold() for w in words)
        ]
        if not found:
            return "No goals."
        found.sort(key=lambda g: g.updated_at, reverse=True)
        return "\n".join(self._text.line(g) for g in found[:MAX_RESULTS])
