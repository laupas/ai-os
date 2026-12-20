from aios.audit.audit_trail import AuditTrail
from aios.entities.approvals.approval import Approval
from aios.entities.audit.audit_action import AuditAction
from aios.entities.users.user import User
from aios.storage.collection import Collection


class ApprovalAudit:
    """Each answer to an approval in the audit trail, one entry per approval: who
    answered what, for whom when it was someone else's question, and whether in
    an "approve all" or making a standing rule. The actor is the answering user,
    wherever they answered."""

    AREA = "approvals"

    def __init__(self, trail: AuditTrail, users: Collection[User]) -> None:
        self._trail = trail
        self._users = users

    async def answered(self, approval: Approval) -> None:
        parts = [f"{approval.answer}: {approval.question.splitlines()[0][:200]}"]
        if approval.batch_id:
            parts.append(f"in approve all {approval.batch_id}")
        if approval.requester_id and approval.requester_id != approval.answered_by:
            requester = self._users.get(approval.requester_id)
            parts.append(f"for {requester.name if requester else approval.requester_id}")
        if approval.rule_id:
            parts.append(f"allowed from now on (rule {approval.rule_id})")
        await self._trail.record(
            self.AREA, approval.id, AuditAction.PERFORMED, detail="; ".join(parts)
        )

    async def batch(self, batch_id: str, detail: str) -> None:
        await self._trail.record(
            self.AREA, f"approve all {batch_id}", AuditAction.PERFORMED, detail=detail
        )
