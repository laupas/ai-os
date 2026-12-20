from typing import Any

from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_call import ApprovalCall


class AllowOffer:
    """Which "allow from now on" an approval offers, and how a channel labels it.

    Nothing unless the approval carries its call (`LiftableRule` set it: the
    question is one an approver may lift) and the person it was asked for, whose
    calls a rule covers unless the console's approver widens it. The same call
    always; the same values
    for some of its arguments when it has any (in the console the approver picks
    them; a chat button offers it only when the call names a recipient, path or
    destination, and keeps those); the tool for its agent always."""

    TARGET_KEYS = (
        "to",
        "recipient",
        "recipients",
        "destination",
        "channel",
        "chat_id",
        "email",
        "address",
        "path",
        "file_path",
        "url",
        "workflow",
        "agent",
    )

    @classmethod
    def scopes(cls, approval: Approval) -> list[AllowScope]:
        if approval.call is None or approval.subject is not None or approval.requester_id is None:
            return []
        scopes = [AllowScope.EXACT]
        if approval.call.tool_input:
            scopes.append(AllowScope.PATTERN)
        scopes.append(AllowScope.TOOL)
        return scopes

    @classmethod
    def buttons(cls, approval: Approval) -> list[AllowScope]:
        """The scopes a chat button offers: a pattern only with arguments to keep."""
        return [
            s
            for s in cls.scopes(approval)
            if s is not AllowScope.PATTERN or cls.target_keys(approval.call)  # type: ignore[arg-type]
        ]

    @classmethod
    def target_keys(cls, call: ApprovalCall) -> list[str]:
        return [k for k in cls.TARGET_KEYS if cls._plain(call.tool_input.get(k))]

    @classmethod
    def label(cls, approval: Approval, scope: AllowScope) -> str:
        call = approval.call
        assert call is not None
        if scope is AllowScope.EXACT:
            return "Always allow this exact call"
        if scope is AllowScope.PATTERN:
            shown = ", ".join(str(call.tool_input[k]) for k in cls.target_keys(call))
            return f"Always allow for {shown}"[:75]
        tool = ToolInputPreview.tool_title(call.tool_name)
        whose = f"for {call.agent}" if call.agent else "in direct calls"
        return f"Always allow {tool} {whose}"[:75]

    @staticmethod
    def _plain(value: Any) -> bool:
        return isinstance(value, (str, int, float, bool)) and str(value) != ""
