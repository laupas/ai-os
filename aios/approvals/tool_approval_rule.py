import json

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.tool_approval import ToolApproval


class ToolApprovalRule(ApprovalRule):
    """Asks before a tool set to `ask`, for the calling agent or for all of them.

    Never allows anything itself, so the rules after it still apply to a tool set to
    `allow`.
    """

    def __init__(self, approvals: PermissionSettings) -> None:
        self._approvals = approvals

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if self._approvals.tool(call.agent, call.tool_name) is not ToolApproval.ASK:
            return None
        details = json.dumps(call.tool_input, ensure_ascii=False)[:500]
        return PolicyDecision.ask(f"Allow {call.tool_name}?\n{details}")
