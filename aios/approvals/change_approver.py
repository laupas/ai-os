from abc import abstractmethod

from aios.approvals.approver_check import ApproverCheck
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer


class ChangeApprover(ApproverCheck):
    """Lets somebody approve an agent's change when they could make that very change
    themselves in the console: approving it then gives nothing its approver could
    not have given. One per kind of change (`kinds`, as `ApprovalChange.kind`)."""

    kinds: tuple[str, ...] = ()

    def __init__(self, authorizer: Authorizer) -> None:
        self._authorizer = authorizer

    def allows(self, user: User, approval: Approval) -> bool:
        change = approval.change
        if change is None or change.kind not in self.kinds:
            return False
        actor = ActingUser(user=user, permissions=self._authorizer.permissions_of(user))
        return self.refusal(actor, change) is None

    @abstractmethod
    def refusal(self, actor: ActingUser, change: ApprovalChange) -> str | None:
        """Why `actor`, with the rights they act with, could not make `change`
        themselves; None: they could."""

    @staticmethod
    def lacks(actor: ActingUser, permission: Permission) -> str | None:
        return None if actor.can(permission) else f"you do not have the right {permission}"
