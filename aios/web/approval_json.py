from typing import Any

from aios.approvals.allow_offer import AllowOffer
from aios.approvals.approver_judge import ApproverJudge
from aios.approvals.batchable import Batchable
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.approval import Approval
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection


class ApprovalJson:
    """A pending approval as the console shows it, to one viewer: what it asks, for
    whom, how the viewer comes to answer it (their own, their team's, anyone's), the
    "allow from now on" it offers and how far the viewer may widen it (the arguments
    a pattern may keep, the person, a team, everyone), and whether it is a
    configuration change (never in an "approve all")."""

    def __init__(
        self,
        users: Collection[User],
        judge: ApproverJudge,
        teams: Collection[Team] | None = None,
    ) -> None:
        self._users = users
        self._judge = judge
        self._teams = teams

    def of(self, approval: Approval, viewer: User | None) -> dict[str, Any]:
        requester = self._users.get(approval.requester_id) if approval.requester_id else None
        reach = self._judge.reach(viewer, approval)
        return {
            "id": approval.id,
            "conversation_id": approval.conversation_id,
            "channel": approval.binding.channel,
            "question": approval.question,
            "options": approval.options,
            "preview": approval.preview.model_dump(mode="json") if approval.preview else None,
            "voice_answerable": approval.voice_answerable,
            "created_at": approval.created_at.isoformat(),
            "requester": {"id": requester.id, "name": requester.name} if requester else None,
            "reach": reach.value if reach else None,
            **self.choices(approval),
            "reaches": self._reaches(approval, viewer, requester),
        }

    def _reaches(
        self, approval: Approval, viewer: User | None, requester: User | None
    ) -> list[dict[str, Any]]:
        """Whose calls the viewer may let a rule from this approval cover."""
        if viewer is None or requester is None or not AllowOffer.scopes(approval):
            return []
        shown: list[dict[str, Any]] = [{"reach": AllowReach.PERSON.value, "name": requester.name}]
        admin = self._judge.holds(viewer, Permission.ADMINISTER)
        if admin:
            team_ids = list(requester.team_ids)
        elif self._judge.holds(viewer, Permission.APPROVE_TEAM):
            team_ids = [t for t in viewer.team_ids if t in requester.team_ids]
        else:
            team_ids = []
        for team_id in team_ids:
            team = self._teams.get(team_id) if self._teams is not None else None
            shown.append(
                {
                    "reach": AllowReach.TEAM.value,
                    "team_id": team_id,
                    "name": team.name if team else team_id,
                }
            )
        if admin:
            shown.append({"reach": AllowReach.EVERYONE.value, "name": ""})
        return shown

    @staticmethod
    def choices(approval: Approval) -> dict[str, Any]:
        """What a card offers besides the answers, wherever it is shown."""
        return {
            # Reviewed by itself, never in an "approve all" (`Batchable`).
            "configuration": not Batchable.of(approval),
            "allow": [
                {"scope": scope.value, "label": AllowOffer.label(approval, scope)}
                for scope in AllowOffer.scopes(approval)
            ],
            "arguments": sorted(approval.call.tool_input) if approval.call else [],
            "tool": ToolInputPreview.tool_title(approval.call.tool_name) if approval.call else None,
            "agent": approval.call.agent if approval.call else None,
        }
