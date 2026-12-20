from aios.approvals.change_approver import ChangeApprover
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.users.acting_user import ActingUser


class ConnectorChangeApprover(ChangeApprover):
    """A connector change is approved by whoever may manage connectors: a powerful
    right, so only while they have activated it."""

    kinds = ("connectors",)

    def refusal(self, actor: ActingUser, change: ApprovalChange) -> str | None:
        return self.lacks(actor, Permission.MANAGE_CONNECTORS)
