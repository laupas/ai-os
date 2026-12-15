from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.users.permission import Permission
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.message_recipients import MessageRecipients
from aios.tools.message_routes import MessageRoutes
from aios.tools.send_message_tool import SendMessageTool
from aios.users.authorizer import Authorizer


class SendMessageApprovalRule(ApprovalRule):
    """Users with `receive_unapproved` get messages directly; anyone else only
    after a human said yes. A message to a team is asked once, naming everyone it
    reaches, unless all of them may receive it unapproved. Unknown recipients, and
    a team nobody of which can be reached that way, are refused outright."""

    TOOL = AiosToolServer.TOOL_PREFIX + SendMessageTool.NAME

    def __init__(
        self,
        recipients: MessageRecipients,
        authorizer: Authorizer,
        routes: MessageRoutes | None = None,
    ) -> None:
        self._recipients = recipients
        self._authorizer = authorizer
        self._routes = routes or MessageRoutes()

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != self.TOOL:
            return None
        recipient = str(call.tool_input.get("recipient", ""))
        named = str(call.tool_input.get("via") or "") or None
        found = self._recipients.find(recipient)
        if found is None:
            return PolicyDecision.deny(f"No user or team called {recipient!r}.")
        reached = [
            (u, via, u.account_for(via))
            for u in found.users
            if (via := self._routes.via(u, named)) is not None
        ]
        if not reached:
            way = f"a {named} account" if named else "any account a message can go to"
            if found.team:
                return PolicyDecision.deny(f"Nobody in {found.label} has {way}.")
            return PolicyDecision.deny(f"{found.label} has no {way}.")
        if all(self._authorizer.has(u, Permission.RECEIVE_UNAPPROVED) for u, _, _ in reached):
            return PolicyDecision.allow()
        ways = {via for _, via, _ in reached}
        who = ", ".join(
            f"{u.name} ({a.address})" if len(ways) == 1 else f"{u.name} ({via}: {a.address})"
            for u, via, a in reached
            if a is not None
        )
        target = f"{found.label}: {who}" if found.team else who
        text = str(call.tool_input.get("text", ""))
        way = f"{next(iter(ways))} " if len(ways) == 1 else ""
        return PolicyDecision.ask_about(
            ApprovalPreview(
                title=f"Send this {way}message?",
                fields=[PreviewField(label="To", value=target)],
                sections=[ToolInputPreview.section(text)] if text else [],
            )
        )
