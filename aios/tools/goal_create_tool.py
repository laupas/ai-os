from typing import Any

from pydantic import ValidationError

from aios.entities.agents.agent import Agent
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_book import GoalBook
from aios.goals.goal_draft import GoalDraft
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.goals.goal_owner_verdict import GoalOwnerVerdict
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError

WAIT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "on": {"type": "string", "description": "Who or what it waits for."},
        "expected_at": {
            "type": "string",
            "description": "When that should have happened, ISO 8601 with an offset.",
        },
    },
    "required": ["on", "expected_at"],
}


class GoalCreateTool(AiosTool):
    """Makes a goal from the conversation, which then belongs to it. Whether that
    may happen, and who says yes first, is `GoalApprovalRule`'s: always the turn's
    user for their own goal or their team's, an approver for someone else's unless
    every person it reaches may be messaged unasked."""

    NAME = "goal_create"

    def __init__(self, book: GoalBook, owners: GoalOwnerCheck, agents: Collection[Agent]) -> None:
        self._book = book
        self._owners = owners
        self._agents = agents

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            'Keep track of a long-running goal across conversations and days ("find a '
            'plumber and book a date before Friday"). Offer it when the user takes on '
            "something that will take more than this conversation; they are asked to "
            "confirm before it is made. `owner`: empty for the user, or a person's name, "
            "or `team:<id>` / a team's name. `waiting_on` (who or what, and when it is "
            "expected) makes ai-os check on it by itself once that date passes. This "
            "conversation becomes part of the goal."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "title": {"type": "string"},
                "done_when": {"type": "string", "description": "What done looks like."},
                "owner": {"type": "string"},
                "due_on": {"type": "string", "description": "YYYY-MM-DD"},
                "next_steps": {"type": "array", "items": {"type": "string"}},
                "waiting_on": WAIT_SCHEMA,
                "agent": {
                    "type": "string",
                    "description": "The agent responsible, which gets its follow-ups.",
                },
            },
            "required": ["title"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        fields = {k: v for k, v in args.items() if k != "owner" and v not in (None, "")}
        try:
            draft = GoalDraft.model_validate(fields)
        except ValidationError as exc:
            raise ToolError(f"Not a valid goal: {exc.errors()[0]['msg']}") from exc
        if draft.agent is not None and self._agents.get(draft.agent) is None:
            raise ToolError(f"There is no agent {draft.agent!r}.")
        owner = self._owners.decide(context.user, args.get("owner"))
        if owner.verdict is GoalOwnerVerdict.REFUSED:
            raise ToolError(owner.reason)
        actor = GoalActor(
            author=context.user.id, agent=context.agent, conversation_id=context.conversation_id
        )
        goal = await self._book.create(draft, owner, context.user.id, actor)
        return f"Created goal {goal.id} for {owner.label}; this conversation belongs to it."
