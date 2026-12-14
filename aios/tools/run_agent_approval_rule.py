from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.run_agent_tool import RunAgentTool


class RunAgentApprovalRule(ApprovalRule):
    """Asks before an agent starts another one, unless the calling agent (or
    aios.yaml) has `mcp__aios__run_agent` set to `allow`. Refuses, before anyone
    is asked, an agent that is off, not the user's, the orchestrator or the
    configurator, and any start from a conversation that was itself started so:
    one hop at most, so agents cannot start each other in a loop."""

    TOOL = AiosToolServer.TOOL_PREFIX + RunAgentTool.NAME

    def __init__(
        self,
        agents: AgentCatalog,
        conversations: Collection[Conversation],
        permissions: PermissionSettings,
    ) -> None:
        self._agents = agents
        self._conversations = conversations
        self._permissions = permissions

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != self.TOOL:
            return None
        name = str(call.tool_input.get("agent", ""))
        target = next(
            (a for a in RunAgentTool.startable(self._agents, call.user) if a.id == name), None
        )
        if target is None:
            return PolicyDecision.deny(
                f"{name or 'That agent'} cannot be started for {call.user.name}."
            )
        prompt = str(call.tool_input.get("prompt", "")).strip()
        if not prompt:
            return PolicyDecision.deny("Give the agent a prompt.")
        origin = self._conversations.get(call.conversation_id)
        if origin is not None and origin.started_from is not None:
            return PolicyDecision.deny(
                "This conversation was itself started by an agent; it may not start another."
            )
        setting = self._permissions.tool(call.agent, self.TOOL)
        if setting is ToolApproval.DENY:
            return PolicyDecision.deny(f"{call.agent or 'This agent'} may not start agents.")
        if setting is ToolApproval.ALLOW:
            return PolicyDecision.allow()
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Start the agent {target.id} in a new conversation?",
                fields=[PreviewField(label="Agent", value=target.description)]
                if target.description
                else [],
                sections=[ToolInputPreview.section(prompt, "Prompt")],
            )
        )
