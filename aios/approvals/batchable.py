from aios.entities.approvals.approval import Approval
from aios.entities.users.permission import Permission


class Batchable:
    """Whether an approval may be part of an "approve all": a tool question only
    (`approve`, with options Yes and No). Never a configuration change, a detached
    approval (a skill proposal), an agent's own question (`ask_human`, a workflow's
    approve step, which wants to be read) or one asked with another right (an
    agent's write to users, groups or shared memories): each of those is reviewed
    by itself."""

    @staticmethod
    def of(approval: Approval) -> bool:
        return (
            approval.change is None
            and approval.subject is None
            and not approval.voice_answerable
            and approval.approver_permission is Permission.APPROVE
            and "Yes" in approval.options
        )
