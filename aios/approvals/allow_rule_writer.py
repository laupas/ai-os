from collections.abc import Callable
from contextlib import AbstractAsyncContextManager
from datetime import timedelta

from aios.approvals.allow_offer import AllowOffer
from aios.approvals.allow_refused_error import AllowRefusedError
from aios.approvals.allow_request import AllowRequest
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.audit.audit_trail import AuditTrail
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.argument_digest import ArgumentDigest
from aios.entities.audit.audit_action import AuditAction
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection

YES = "Yes"


class AllowRuleWriter:
    """Makes and removes standing rules: one commit each in the configuration
    repository, authored by the approver, and one entry in the audit trail.

    A rule is made only from the approval's own call (never from what the request
    says), only after a Yes, only for an approval that offers that scope, and only
    by someone who may answer it (`ApproverJudge`)."""

    AREA = "approval-rules"

    def __init__(
        self,
        rules: Collection[AllowRule],
        commit: Callable[[str], AbstractAsyncContextManager[None]],
        judge: ApproverJudge,
        trail: AuditTrail,
        clock: Clock,
        ids: IdGenerator,
        default_days: Callable[[], int],
        users: Collection[User] | None = None,
    ) -> None:
        self._rules = rules
        # The configuration repository's `batch`: what is written inside is one commit.
        self._commit = commit
        self._judge = judge
        self._trail = trail
        self._clock = clock
        self._ids = ids
        self._default_days = default_days
        self._users = users

    def refusal(self, approval: Approval, user: User, request: AllowRequest) -> str | None:
        """Why `user`'s answer `approval.answer` with `request` would make no rule."""
        if approval.answer != YES:
            return "Only a Yes can be allowed from now on."
        if approval.call is None or request.scope not in AllowOffer.scopes(approval):
            return "This question cannot be allowed from now on."
        if not self._judge.may_answer(user, approval):
            return "You may not approve this."
        reach = self._reach_refusal(approval, user, request)
        if reach is not None:
            return reach
        try:
            self._arguments(request, approval)
        except AllowRefusedError as exc:
            return str(exc)
        return None

    def _reach_refusal(self, approval: Approval, user: User, request: AllowRequest) -> str | None:
        """Whether the author may answer for everyone the rule would cover."""
        admin = self._judge.holds(user, Permission.ADMINISTER)
        if request.reach is AllowReach.PERSON:
            if approval.requester_id is None:
                return (
                    "This question was asked for nobody: only an administrator allows it "
                    "for everyone."
                )
            return None  # whoever may answer it may answer it for that person
        if request.reach is AllowReach.TEAM:
            if not request.team_id:
                return "Choose the team."
            if admin:
                return None
            if (
                self._judge.holds(user, Permission.APPROVE_TEAM)
                and request.team_id in user.team_ids
            ):
                return None
            return "You may allow this only for a team of yours, with approve_team."
        return None if admin else "Only an administrator allows this for everyone."

    async def make(self, approval: Approval, user: User, request: AllowRequest) -> AllowRule:
        """As the approver: the caller runs it with them as `CurrentAuthor`."""
        refused = self.refusal(approval, user, request)
        if refused is not None:
            raise AllowRefusedError(refused)
        call = approval.call
        assert call is not None
        now = self._clock.now()
        days = self._default_days() if request.days is None else request.days
        rule = AllowRule(
            id=self._ids.new_id(),
            scope=request.scope,
            tool_name=call.tool_name,
            agent=call.agent,
            arguments=self._arguments(request, approval),
            approver_permission=approval.approver_permission,
            author_id=user.id,
            author_name=user.name,
            reach=request.reach,
            owner_id=approval.requester_id if request.reach is AllowReach.PERSON else None,
            owner_name=self._name(approval.requester_id)
            if request.reach is AllowReach.PERSON
            else "",
            team_id=request.team_id if request.reach is AllowReach.TEAM else None,
            from_approval=approval.id,
            created_at=now,
            expires_at=now + timedelta(days=days) if days else None,
        )
        message = f"{self.AREA}/{rule.id}: {user.name} allows {self.describe(rule)}"
        await self._write(rule, message)
        return rule

    def _name(self, user_id: str | None) -> str:
        owner = self._users.get(user_id) if self._users is not None and user_id else None
        return owner.name if owner is not None else (user_id or "")

    async def remove(self, rule: AllowRule, by: User) -> None:
        """As the caller of the console's request, whose author is already set."""
        message = f"{self.AREA}/{rule.id}: {by.name} removes {self.describe(rule)}"
        async with self._commit(message):
            await self._rules.delete(rule.id)
        await self._trail.record(self.AREA, rule.id, AuditAction.DELETED, detail=message)

    @staticmethod
    def describe(rule: AllowRule) -> str:
        tool = ToolInputPreview.tool_title(rule.tool_name)
        whose = f"for {rule.agent}" if rule.agent else "in direct calls"
        reach = {
            AllowReach.PERSON: f"of {rule.owner_name or rule.owner_id}",
            AllowReach.TEAM: f"of team {rule.team_id}",
            AllowReach.EVERYONE: "of everyone",
        }[rule.reach]
        if rule.scope is AllowScope.EXACT:
            return f"{tool} {whose} ({reach}), this exact call"
        if rule.scope is AllowScope.PATTERN:
            # The names only: the values are kept as digests, never shown or committed.
            shown = ", ".join(sorted(rule.arguments))
            return f"{tool} {whose} ({reach}) with the same {shown}"
        return f"{tool} {whose} ({reach})"

    async def _write(self, rule: AllowRule, message: str) -> None:
        async with self._commit(message):
            await self._rules.put(rule)
        await self._trail.record(self.AREA, rule.id, AuditAction.CREATED, detail=message)

    @staticmethod
    def _arguments(request: AllowRequest, approval: Approval) -> dict[str, object]:
        call = approval.call
        assert call is not None
        if request.scope is AllowScope.EXACT:
            return {ArgumentDigest.WHOLE: ArgumentDigest.of(call.tool_input)}
        if request.scope is AllowScope.TOOL:
            return {}
        keys = request.keys if request.keys is not None else AllowOffer.target_keys(call)
        if not keys or any(k not in call.tool_input for k in keys):
            raise AllowRefusedError("Choose arguments the call has.")
        return {k: ArgumentDigest.of(call.tool_input[k]) for k in keys}
