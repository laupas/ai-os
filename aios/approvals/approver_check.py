from abc import ABC, abstractmethod

from aios.entities.approvals.approval import Approval
from aios.entities.users.user import User


class ApproverCheck(ABC):
    """Who else may answer an approval, besides whoever holds the right it names
    (`Approval.approver_permission`). Only ever widens who may answer: a check that
    says no leaves that right in place."""

    @abstractmethod
    def allows(self, user: User, approval: Approval) -> bool:
        """Whether `user`, who lacks the approval's right, may answer it all the same."""
