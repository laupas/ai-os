from abc import ABC, abstractmethod

from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.user import User


class ConfigChangeCheck(ABC):
    """Whether whoever asks the configurator for a change could approve it
    themselves, so that they are told before the question goes to somebody else
    (`ConfigChangeApprovalRule`)."""

    @abstractmethod
    def why_administrator(self, user: User, change: ApprovalChange) -> str | None:
        """Why only an administrator may approve `change` for `user`; None: `user`
        may approve it themselves."""
