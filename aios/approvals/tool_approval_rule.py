from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.agents.tool_approval import ToolApproval


class ToolApprovalRule(ApprovalRule):
    """Asks before a tool set to `ask`, for the calling agent or for all of them.

    Never allows anything itself: `allow` only means this rule does not ask. It comes
    after the rules ai-os keeps itself (`KeptRule`), so an `ask` here never takes the
    place of their refusal or their own question.
    """

    def __init__(self, approvals: PermissionSettings) -> None:
        self._approvals = approvals

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if self._approvals.tool(call.agent, call.tool_name) is not ToolApproval.ASK:
            return None
        title = f"Allow {ToolInputPreview.tool_title(call.tool_name)}?"
        return PolicyDecision.ask_about(ToolInputPreview.of(title, call.tool_input))
