from pydantic import BaseModel

from aios.approvals.policy_verdict import PolicyVerdict
from aios.entities.approvals.approval_call import ApprovalCall
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.users.permission import Permission


class PolicyDecision(BaseModel):
    verdict: PolicyVerdict
    reason: str = ""
    question: str = ""
    preview: ApprovalPreview | None = None
    approver_permission: Permission = Permission.APPROVE
    change: ApprovalChange | None = None
    """The configuration change asked about, kept on the approval."""
    call: ApprovalCall | None = None
    """Set by `LiftableRule` on a question no standing rule covered yet: the call,
    kept on the approval so its approver may allow it from now on. Never set on a
    question ai-os always asks."""
    liftable: bool = True
    """False on a question a wrapped rule asks only because something went wrong
    (a code connector's own check failed): no standing rule skips it, and none is
    offered from it."""

    @classmethod
    def allow(cls) -> "PolicyDecision":
        return cls(verdict=PolicyVerdict.ALLOW)

    @classmethod
    def deny(cls, reason: str) -> "PolicyDecision":
        return cls(verdict=PolicyVerdict.DENY, reason=reason)

    @classmethod
    def ask(
        cls,
        question: str,
        approver_permission: Permission = Permission.APPROVE,
        preview: ApprovalPreview | None = None,
        change: ApprovalChange | None = None,
    ) -> "PolicyDecision":
        return cls(
            verdict=PolicyVerdict.ASK,
            question=question,
            preview=preview,
            approver_permission=approver_permission,
            change=change,
        )

    @classmethod
    def ask_about(
        cls,
        preview: ApprovalPreview,
        approver_permission: Permission = Permission.APPROVE,
        change: ApprovalChange | None = None,
    ) -> "PolicyDecision":
        """Asks with `preview` laid out, and its text as the plain question."""
        return cls.ask(preview.text(), approver_permission, preview, change)
