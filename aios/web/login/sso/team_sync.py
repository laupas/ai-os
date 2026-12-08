import logging

from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class TeamSync:
    """Keeps a user's mapped teams as a sign-in provider says: a team the map names
    is added when the provider sent its value and taken away when it did not. Teams
    the map does not name (given by hand in the console) are never touched. A team
    gives no right, so any team may be filled from a token."""

    def __init__(self, users: Collection[User], teams: Collection[Team]) -> None:
        self._users = users
        self._teams = teams

    def refusal(self, team_id: str) -> str | None:
        """Why `team_id` may not be filled from a provider's groups, or None."""
        return None if self._teams.get(team_id) is not None else f"there is no team {team_id}"

    async def sync(self, user: User, values: list[str], team_map: dict[str, str]) -> User:
        mapped = {t for t in team_map.values() if self.refusal(t) is None}
        wanted = {team_map[v] for v in values if team_map.get(v) in mapped}
        kept = [t for t in user.team_ids if t not in mapped or t in wanted]
        team_ids = kept + sorted(wanted - set(kept))
        if team_ids == user.team_ids:
            return user
        current = self._users.get(user.id) or user
        updated = current.model_copy(update={"team_ids": team_ids})
        await self._users.put(updated)
        log.info("sso: %s's teams are now %s", user.name, ", ".join(team_ids) or "none")
        return updated
