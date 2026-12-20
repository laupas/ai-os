from typing import Any

from aios.approvals.change_approver import ChangeApprover
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer

KIND = "data:triggers"


class TriggerWriteApprover(ChangeApprover):
    """An agent writing a trigger is approved by whoever could write it on the
    Triggers page: their own with `manage_triggers`; a sync trigger with
    `manage_sync`, whoever it runs for. Anyone else's stays with administrators."""

    kinds = (KIND,)

    def __init__(self, authorizer: Authorizer, triggers: Collection[Trigger]) -> None:
        super().__init__(authorizer)
        self._triggers = triggers

    def refusal(self, actor: ActingUser, change: ApprovalChange) -> str | None:
        current = self._triggers.get(change.name)
        before = current.model_dump(mode="json") if current is not None else None
        after = change.document if change.action == "save" else None
        documents = [d for d in (before, after) if d]
        if any(d.get("sync") for d in documents):
            return self.lacks(actor, Permission.MANAGE_SYNC)
        lacking = self.lacks(actor, Permission.MANAGE_TRIGGERS)
        if lacking is not None:
            return lacking
        if any(self._owner(d) != actor.user.id for d in documents):
            return "only an administrator approves a trigger that runs for someone else"
        return None

    @staticmethod
    def _owner(document: dict[str, Any]) -> str | None:
        owner = document.get("user_id")
        return str(owner) if owner is not None else None
