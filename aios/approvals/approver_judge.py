from collections.abc import Callable
from datetime import UTC, datetime

from aios.approvals.approval_reach import ApprovalReach
from aios.approvals.approver_check import ApproverCheck
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer


class ApproverJudge:
    """Who may answer an approval.

    A tool question (`approve`) is answered by the person it is asked for with
    `approve_own`, by anyone who shares a team with them now with `approve_team`, and
    by an administrator; with nobody it is asked for, by an administrator only. Any
    other question by whoever holds the right it names, or whom an `ApproverCheck`
    lets answer it all the same (someone who could make that change themselves).

    Rights are those active now (`Authorizer.permissions_of`): a powerful one only
    while activated. A standing rule is judged by its author's eligible rights
    instead (`eligible=True`), so it outlives an activation but not the right.

    The one place this is decided. An answer, a standing rule ("allow from now on",
    judged again on every call) and a batch all ask here, so none of them reaches
    further than answering the question one by one would."""

    _PROBE_BINDING = ChannelBinding(channel="", address="", thread="")
    _EPOCH = datetime(1970, 1, 1, tzinfo=UTC)

    def __init__(
        self,
        authorizer: Authorizer,
        checks: Callable[[], list[ApproverCheck]],
        users: Collection[User] | None = None,
    ) -> None:
        self._authorizer = authorizer
        # A getter: the checks are built after the approval service, by what needs it.
        self._checks = checks
        self._users = users

    def may_answer(self, user: User | None, approval: Approval, eligible: bool = False) -> bool:
        return self.reach(user, approval, eligible) is not None

    def reach(
        self, user: User | None, approval: Approval, eligible: bool = False
    ) -> ApprovalReach | None:
        """How `user` comes to answer it: their own, their team's, as an
        administrator or holder of its right; None when they may not."""
        if user is None:
            return None
        rights = (
            self._authorizer.eligible_of(user)
            if eligible
            else self._authorizer.permissions_of(user)
        )
        if approval.approver_permission is Permission.APPROVE:
            mine = approval.requester_id is not None and approval.requester_id == user.id
            if mine and rights & {Permission.APPROVE_OWN, Permission.APPROVE_TEAM}:
                return ApprovalReach.MINE
            if Permission.APPROVE_TEAM in rights and self._shares_team(user, approval):
                return ApprovalReach.TEAM
            if Permission.ADMINISTER in rights:
                return ApprovalReach.MINE if mine else ApprovalReach.ALL
        elif approval.approver_permission in rights:
            return ApprovalReach.ALL
        if not eligible and any(check.allows(user, approval) for check in self._checks()):
            return ApprovalReach.ALL
        return None

    def holds(self, user: User, permission: Permission) -> bool:
        """Whether `user` holds `permission` now."""
        return self._authorizer.has(user, permission)

    def has_eligible(self, user: User, permission: Permission) -> bool:
        return self._authorizer.has_eligible(user, permission)

    def _shares_team(self, user: User, approval: Approval) -> bool:
        if approval.requester_id is None or self._users is None:
            return False
        requester = self._users.get(approval.requester_id)
        return requester is not None and bool(set(requester.team_ids) & set(user.team_ids))

    def may_approve(
        self,
        user: User | None,
        permission: Permission,
        change: ApprovalChange | None = None,
        requester_id: str | None = None,
        eligible: bool = False,
    ) -> bool:
        """Whether `user` could answer a question asked with this right about this
        change, for this person, were it put to them now."""
        probe = Approval(
            id="",
            conversation_id="",
            binding=self._PROBE_BINDING,
            question="",
            options=[],
            approver_permission=permission,
            change=change,
            requester_id=requester_id,
            created_at=self._EPOCH,
        )
        return self.may_answer(user, probe, eligible)
