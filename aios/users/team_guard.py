from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.authorizer import Authorizer


class TeamGuard:
    """Who is in a team where somebody answers the team's questions (`approve_team`)
    changes only by an administrator: otherwise whoever manages teams could join one
    to read its questions, or bring someone into their own to read theirs."""

    def __init__(self, users: Collection[User], authorizer: Authorizer) -> None:
        self._users = users
        self._authorizer = authorizer

    def refusal(self, team_ids: set[str], members: list[User]) -> str | None:
        """Why changing whether `members` are in these teams needs an administrator;
        None: it does not. It does when one of the teams has somebody who answers its
        questions, or one of the members answers a team's questions."""
        answering = [
            u.name for u in members if self._authorizer.has_eligible(u, Permission.APPROVE_TEAM)
        ]
        if answering:
            return (
                f"{', '.join(answering)} answers the questions of their teams (approve_team): "
                "their teams change only by an administrator"
            )
        guarded = sorted(
            t
            for t in team_ids
            if any(
                t in u.team_ids and self._authorizer.has_eligible(u, Permission.APPROVE_TEAM)
                for u in self._users.all()
            )
        )
        if not guarded:
            return None
        return (
            f"somebody answers the questions of {', '.join(guarded)} (approve_team): "
            "who is in it changes only by an administrator"
        )
