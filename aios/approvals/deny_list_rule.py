from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.tool_approval import ToolApproval


class DenyListRule(ApprovalRule):
    """Refuses tools set to `deny` in `permissions` (globally, or in the calling
    agent's own), as they are now."""

    def __init__(self, approvals: PermissionSettings) -> None:
        self._approvals = approvals

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if self._approvals.tool(call.agent, call.tool_name) is ToolApproval.DENY:
            return PolicyDecision.deny(f"The tool {call.tool_name} is switched off for ai-os.")
        return None
