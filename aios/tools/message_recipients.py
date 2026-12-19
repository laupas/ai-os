from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.tools.found_recipients import FoundRecipients

TEAM_PREFIX = "team:"


class MessageRecipients:
    """Who a `send_message` recipient names: a user by name or alias, or a team
    (`team:<id>`, or its name when no user has it), whose members are then each
    sent the message."""

    def __init__(self, users: Collection[User], teams: Collection[Team] | None = None) -> None:
        self._users = users
        self._teams = teams

    def find(self, recipient: str) -> FoundRecipients | None:
        wanted = recipient.strip()
        if not wanted.casefold().startswith(TEAM_PREFIX):
            user = self._users.find(lambda u: u.matches_name(wanted))
            if user is not None:
                return FoundRecipients(label=user.name, users=[user], team=False)
        team = self._team(wanted)
        if team is None:
            return None
        members = sorted(
            self._users.filter(lambda u: team.id in u.team_ids), key=lambda u: u.name.casefold()
        )
        return FoundRecipients(
            label=f"the team {team.name}", users=members, team=True, team_id=team.id
        )

    def _team(self, wanted: str) -> Team | None:
        if self._teams is None:
            return None
        key = wanted[len(TEAM_PREFIX) :] if wanted.casefold().startswith(TEAM_PREFIX) else wanted
        key = key.strip().casefold()
        return self._teams.find(lambda t: key in (t.id.casefold(), t.name.casefold()))
