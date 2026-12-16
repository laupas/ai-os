from typing import Any

from pydantic import ValidationError

from aios.skill_proposals.skill_proposal_error import SkillProposalError
from aios.skill_proposals.skill_proposal_request import SkillProposalRequest
from aios.skill_proposals.skill_proposer import SkillProposer
from aios.tools.aios_tool import AiosTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError


class ProposeSkillTool(AiosTool):
    """Proposes a skill, or a better version of one, learned from a task that
    worked. An administrator approves it; the turn does not wait. Whether an agent
    has it is its `propose_skills` setting (`SkillProposalRule`)."""

    NAME = "propose_skill"

    def __init__(self, proposer: SkillProposer) -> None:
        self._proposer = proposer

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Propose a skill: a reusable method, written down after a multi-step task "
            "whose way of working succeeded and would help the next time a task like it "
            "comes. Also for improving an existing skill: read it first (it is in your "
            "skills, or ask the configurator) and propose the whole new version under "
            "its name. Not for one-off facts, preferences or anything about a person or "
            "this user: those are memories. Write it for anyone: placeholders such as "
            "<recipient> or ${API_KEY}, never real names, addresses, numbers or secrets "
            "(a proposal holding them is refused). `agents` names the agents that should "
            "get it. An administrator approves or declines it later; nothing changes "
            "until then, so do not wait for it and do not tell the user it is in place."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "name": {
                    "type": "string",
                    "description": "lower-case letters, digits and dashes, e.g. 'monthly-report'",
                },
                "description": {
                    "type": "string",
                    "description": "when to use it: an agent reads this to decide",
                },
                "content": {
                    "type": "string",
                    "description": "the method, as Markdown (SKILL.md without front matter)",
                },
                "agents": {
                    "type": "array",
                    "items": {"type": "string"},
                    "minItems": 1,
                    "description": "the agents that should get the skill",
                },
                "reason": {
                    "type": "string",
                    "description": "what worked and why it is worth keeping, for the approver",
                },
            },
            "required": ["name", "description", "content", "agents"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        try:
            request = SkillProposalRequest.model_validate(args)
        except ValidationError as exc:
            raise ToolError(f"Not proposed: {exc}") from exc
        try:
            return await self._proposer.propose(
                request, context.agent, context.user, context.conversation_id, context.binding
            )
        except SkillProposalError as exc:
            raise ToolError(str(exc)) from exc
