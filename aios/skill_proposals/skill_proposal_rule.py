from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_proposal_switch import SkillProposalSwitch
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.tools.aios_tool_server import AiosToolServer

TOOL = AiosToolServer.TOOL_PREFIX + "propose_skill"


class SkillProposalRule(ApprovalRule):
    """`propose_skill` is never granted as a tool: the agent's `propose_skills`
    setting decides (`SkillProposalSwitch`). The call itself is not asked, since it
    changes nothing; the proposal is, without holding up the turn."""

    def __init__(self, agents: AgentCatalog, switch: SkillProposalSwitch) -> None:
        self._agents = agents
        self._switch = switch

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != TOOL:
            return None
        agent = self._agents.get(call.agent) if call.agent else None
        if agent is None:
            return PolicyDecision.deny("Only a known agent may propose a skill.")
        if not self._switch.on(agent):
            return PolicyDecision.deny(f"{agent.id} may not propose skills (its setting is off).")
        return PolicyDecision.allow()
