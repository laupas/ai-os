from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.users.audience import Audience

DELEGATE_TOOLS = ("Task", "Agent")
REMOTE_DELEGATE_TOOL = "mcp__aios__run_remote_agent"
"""Handing work to an agent on a runner: granted with delegation, not as a tool."""
DATA_TOOLS = ("data_list_collections", "data_query", "data_get", "data_put", "data_delete")
"""ai-os's data tools: never granted one by one. What an agent may do with them is
its `permissions` on each collection (`DataAccessApprovalRule`)."""
KNOWLEDGE_TOOLS = ("knowledge_search",)
"""ai-os's knowledge search: never granted as a tool. Which collection an agent may
search is the collection's own `agents` list (`KnowledgeAccessApprovalRule`)."""
FILE_TOOLS = ("file_list", "file_read", "file_write", "file_delete")
"""ai-os's file tools: never granted as tools. How far an agent reaches into which
storage is the storage's own `agents` (`StorageAccessApprovalRule`)."""
TURN_TOOLS = ("nothing_to_report",)
"""ai-os tools every agent has, never granted: they only act in the run that asks
for them (a quiet trigger run) and are refused anywhere else."""
SWITCHED_TOOLS = ("propose_skill",)
"""ai-os tools never granted one by one: a setting of the agent decides
(`propose_skills`, by `SkillProposalRule`)."""


class AgentGrantRule(ApprovalRule):
    """Refuses a tool, skill, connector or delegation the calling agent was not granted.

    `run_remote_agent` goes with delegation: an agent that may delegate may hand
    work to the agents on runners available to the user, and no other may. The data
    tools (`DATA_TOOLS`) go with every agent; its `permissions` decide what they
    reach. So do `TURN_TOOLS`, which do nothing outside the run that wants them, and
    `SWITCHED_TOOLS`, which a setting of the agent allows or refuses,
    `KNOWLEDGE_TOOLS`, whose collections name the agents they are granted to, and
    `FILE_TOOLS`, whose storages do.

    It never allows anything itself: a granted call goes on to the rules after it,
    so approvals still apply.

    Also refuses an agent, delegation or connector not available to the user the
    turn is for: the options of a turn leave them out, and this holds even if one
    slipped through.
    """

    def __init__(
        self, agents: AgentCatalog, connectors: ConnectorCatalog, audience: Audience
    ) -> None:
        self._agents = agents
        self._connectors = connectors
        self._audience = audience

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        spec = self._agents.get(call.agent) if call.agent else None
        if spec is None or not spec.enabled:
            return PolicyDecision.deny(
                f"{call.agent or 'An unknown agent'} is not an enabled agent."
            )
        if spec.id != AgentCatalog.ORCHESTRATOR and not self._audience.includes(
            call.user, spec.available_to
        ):
            return PolicyDecision.deny(f"{spec.name} is not available to {call.user.name}.")
        tool = call.tool_name
        if tool == REMOTE_DELEGATE_TOOL:
            return self._remote_delegation(spec.name, spec.builtin_tools, call)
        if tool.startswith("mcp__"):
            server, _, name = tool[5:].partition("__")
            if server == ConnectorCatalog.BUILTIN and (
                name in DATA_TOOLS
                or name in TURN_TOOLS
                or name in SWITCHED_TOOLS
                or name in KNOWLEDGE_TOOLS
                or name in FILE_TOOLS
            ):
                return None
            if not self._connectors.is_enabled(server):
                return PolicyDecision.deny(f"The connector {server} is switched off.")
            if server not in spec.connectors:
                return PolicyDecision.deny(f"{spec.name} may not use the connector {server}.")
            if server != ConnectorCatalog.BUILTIN and not self._connectors.available_to(
                server, call.user, self._audience
            ):
                return PolicyDecision.deny(
                    f"The connector {server} is not available to {call.user.name}."
                )
            granted = spec.connectors[server]
            if granted is not None and name not in granted:
                return PolicyDecision.deny(f"{spec.name} may not use {tool}.")
            return None
        if tool == "Skill":
            skill = str(call.tool_input.get("skill", ""))
            if skill not in spec.skills:
                return PolicyDecision.deny(f"{spec.name} may not use the skill {skill}.")
            return None
        if tool in DELEGATE_TOOLS:
            if not any(t in spec.builtin_tools for t in DELEGATE_TOOLS):
                return PolicyDecision.deny(f"{spec.name} may not delegate.")
            target = str(call.tool_input.get("subagent_type", ""))
            target_spec = next((d for d in self._agents.delegates() if d.id == target), None)
            if target_spec is None:
                return PolicyDecision.deny(f"{target or 'That agent'} is not an enabled agent.")
            if target_spec.remote:
                return PolicyDecision.deny(f"{target} runs on a runner: use run_remote_agent.")
            if not self._audience.includes(call.user, target_spec.available_to):
                return PolicyDecision.deny(f"{target} is not available to {call.user.name}.")
            return None
        if tool not in spec.builtin_tools:
            return PolicyDecision.deny(f"{spec.name} may not use {tool}.")
        return None

    def _remote_delegation(
        self, name: str, builtin_tools: list[str], call: ToolCall
    ) -> PolicyDecision | None:
        if not any(t in builtin_tools for t in DELEGATE_TOOLS):
            return PolicyDecision.deny(f"{name} may not delegate.")
        target = str(call.tool_input.get("agent", ""))
        target_spec = next(
            (d for d in self._agents.delegates() if d.id == target and d.remote), None
        )
        if target_spec is None:
            return PolicyDecision.deny(f"{target or 'That agent'} is not an agent on a runner.")
        if not self._audience.includes(call.user, target_spec.available_to):
            return PolicyDecision.deny(f"{target} is not available to {call.user.name}.")
        return None
