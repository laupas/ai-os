from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.users.permission import Permission
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.message_recipients import MessageRecipients
from aios.tools.send_message_tool import SendMessageTool
from aios.users.authorizer import Authorizer


class SendMessageApprovalRule(ApprovalRule):
    """Users with `receive_unapproved` get messages directly; anyone else only
    after a human said yes. A message to a team is asked once, naming everyone it
    reaches, unless all of them may receive it unapproved. Unknown recipients, and
    a team nobody of which can be reached that way, are refused outright."""

    TOOL = AiosToolServer.TOOL_PREFIX + SendMessageTool.NAME

    def __init__(self, recipients: MessageRecipients, authorizer: Authorizer) -> None:
        self._recipients = recipients
        self._authorizer = authorizer

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != self.TOOL:
            return None
        recipient = str(call.tool_input.get("recipient", ""))
        via = str(call.tool_input.get("via", ""))
        found = self._recipients.find(recipient)
        if found is None:
            return PolicyDecision.deny(f"No user or team called {recipient!r}.")
        reached = [(u, a) for u in found.users if (a := u.account_for(via)) is not None]
        if not reached:
            if found.team:
                return PolicyDecision.deny(f"Nobody in {found.label} has a {via} account.")
            return PolicyDecision.deny(f"{found.label} has no {via} account.")
        if all(self._authorizer.has(u, Permission.RECEIVE_UNAPPROVED) for u, _ in reached):
            return PolicyDecision.allow()
        who = ", ".join(f"{u.name} ({a.address})" for u, a in reached)
        target = f"{found.label}: {who}" if found.team else who
        text = str(call.tool_input.get("text", ""))
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Send this {via} message?",
                fields=[PreviewField(label="To", value=target)],
                sections=[ToolInputPreview.section(text)] if text else [],
            )
        )
