from pydantic import BaseModel

from aios.entities.users.user import User


class FoundRecipients(BaseModel):
    """Whom a `send_message` recipient names: one user, or a team's members."""

    label: str
    """How to name them in a reply or question: a user's name, or `the team <name>`."""
    users: list[User]
    team: bool
    team_id: str | None = None
    """The team's id, when they are a team."""
