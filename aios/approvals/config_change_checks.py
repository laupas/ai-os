from aios.approvals.change_approver import ChangeApprover
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.tools.config_change_check import ConfigChangeCheck
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer


class ConfigChangeChecks(ConfigChangeCheck):
    """Whether whoever asks the configurator for a change could approve it
    themselves: an administrator (once they activate it), or somebody one of the
    `ChangeApprover`s lets make that very change. Judged by the rights they could
    hold (`Authorizer.eligible_of`): who must still activate a right is told so when
    they answer, not refused before the question exists."""

    def __init__(self, authorizer: Authorizer, approvers: list[ChangeApprover]) -> None:
        self._authorizer = authorizer
        self._approvers = approvers

    def why_administrator(self, user: User, change: ApprovalChange) -> str | None:
        if self._authorizer.has_eligible(user, Permission.ADMINISTER):
            return None
        approver = next((a for a in self._approvers if change.kind in a.kinds), None)
        if approver is None:
            return f"only an administrator approves changes to {change.kind}"
        actor = ActingUser(user=user, permissions=self._authorizer.eligible_of(user))
        return approver.refusal(actor, change)
