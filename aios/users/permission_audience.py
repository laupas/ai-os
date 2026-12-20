from aios.entities.users.audience_entry import EVERYONE
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.users.audience import Audience
from aios.users.authorizer import Authorizer


class PermissionAudience(Audience):
    """Administrators are in every audience. Anyone else is when the list names
    `everyone` or one of their groups. No list, or an empty one, means
    administrators only: that is what a new agent or connector starts as. A team
    counts like a group: it lets its members use what is made available to it."""

    def __init__(self, authorizer: Authorizer) -> None:
        self._authorizer = authorizer

    def includes(self, user: User | None, available_to: list[str] | None) -> bool:
        if user is None:
            return False
        # Whoever may administer, activated or not: an audience says who may use
        # something, not who controls ai-os.
        if self._authorizer.has_eligible(user, Permission.ADMINISTER):
            return True
        entries = set(available_to or [])
        return (
            EVERYONE in entries
            or any(f"group:{g}" in entries for g in user.group_ids)
            or any(f"team:{t}" in entries for t in user.team_ids)
        )
