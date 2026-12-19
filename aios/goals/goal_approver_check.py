from aios.approvals.approver_check import ApproverCheck
from aios.entities.approvals.approval import Approval
from aios.entities.users.user import User

GOALS = "goals"
"""`ApprovalChange.kind` of a goal question put to the turn's user."""


class GoalApproverCheck(ApproverCheck):
    """Lets the person a goal question is for answer it, though they need not hold
    `approve`: "keep track of this goal?" and "mark it done?" are the turn's user's
    own decisions (`GoalApprovalRule` names them in `document["asked_of"]`). Nobody
    else is let in by this, and an approver may still answer."""

    def allows(self, user: User, approval: Approval) -> bool:
        change = approval.change
        return (
            change is not None
            and change.kind == GOALS
            and (change.document or {}).get("asked_of") == user.id
        )
