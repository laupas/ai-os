from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.common.clock import Clock
from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection


class AllowRules:
    """The standing rules ("allow from now on") and whether one covers a question.

    A rule covers a question only while it has not expired, matches the call, the
    person it is asked for is within its reach (`AllowRule.covers`), its author
    still exists, and its author could answer that very question for that person
    (`ApproverJudge`, the check every answer passes, with the rights the author is
    eligible for: a rule an administrator made outlives their activation). So it
    never reaches beyond its author, and it stops when they lose the right, by a
    group change, a team change or removal. Never in an anonymous visitor's chat,
    where nobody may answer at all."""

    def __init__(
        self,
        rules: Collection[AllowRule],
        users: Collection[User],
        judge: ApproverJudge,
        clock: Clock,
        conversations: Collection[Conversation],
    ) -> None:
        self._rules = rules
        self._users = users
        self._judge = judge
        self._clock = clock
        self._conversations = conversations

    def covering(self, call: ToolCall, decision: PolicyDecision) -> AllowRule | None:
        if self._visitor(call.conversation_id):
            return None
        for rule in self._rules.all():
            if not rule.matches(call.tool_name, call.tool_input, call.agent):
                continue
            if not rule.covers(call.user.id, call.user.team_ids):
                continue
            if self.why_not(rule, decision, call.user.id) is None:
                return rule
        return None

    def why_not(
        self,
        rule: AllowRule,
        decision: PolicyDecision | None = None,
        requester_id: str | None = None,
    ) -> str | None:
        """None while the rule applies; else why not, as the console shows it.
        Without `decision`, judged against the right that answered its question, for
        the person it names (a team or everyone's: as an administrator would)."""
        if rule.expired(self._clock.now()):
            return "expired"
        author = self._users.get(rule.author_id)
        if author is None:
            return "its author is no longer a user"
        permission = decision.approver_permission if decision else rule.approver_permission
        change = decision.change if decision else None
        if requester_id is not None:
            allowed = self._judge.may_approve(
                author, permission, change, requester_id, eligible=True
            )
        else:
            allowed = self._reaches(author, rule, permission)
        if not allowed:
            return f"{author.name} may no longer approve this"
        return None

    def _reaches(self, author: User, rule: AllowRule, permission: Permission) -> bool:
        if rule.reach is AllowReach.PERSON:
            return self._judge.may_approve(
                author, permission, requester_id=rule.owner_id, eligible=True
            )
        if rule.reach is AllowReach.TEAM:
            if self._judge.may_approve(author, Permission.ADMINISTER, eligible=True):
                return True
            return (
                self._judge.has_eligible(author, Permission.APPROVE_TEAM)
                and rule.team_id in author.team_ids
            )
        return self._judge.may_approve(author, Permission.ADMINISTER, eligible=True)

    def all(self) -> list[AllowRule]:
        return self._rules.all()

    def _visitor(self, conversation_id: str) -> bool:
        conversation = self._conversations.get(conversation_id)
        context = conversation.context if conversation is not None else None
        return context is not None and context.visitor is not None
