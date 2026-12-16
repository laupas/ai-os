from pydantic import BaseModel, Field

from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.entities.users.reach import Reach


class User(BaseModel):
    """Anyone ai-os talks to or sends to."""

    id: str
    name: str
    aliases: list[str] = []
    accounts: list[ChannelAccount] = []
    group_ids: list[str] = []
    """The groups the user is in: their only source of permissions."""
    team_ids: list[str] = []
    """The teams the user is in: what they share with others, never a right."""
    role_ids: list[str] = Field(default=[], exclude=True)
    """Read, never written. Older form: roles, which became groups of the same id. Moved into
    `group_ids` at the next start (`GroupsMigration`)."""
    notes: str | None = None
    language: Language | None = None
    """The language of the console for them, and the one ai-os writes to them in. None:
    the installation's (`language` in aios.yaml)."""
    reach: Reach = Reach()
    """Where conversations they did not start are opened for them (a trigger's run, a
    workflow's question). Their own choice, on the console's settings page."""
    memory_auto_apply: bool = False
    """Memory consolidation may change their own memories without asking first. Off:
    each change waits for them to confirm. Shared memories are always asked."""

    def has_account(self, channel: str, address: str) -> bool:
        return any(a.channel == channel and a.address == address for a in self.accounts)

    def matches_name(self, name: str) -> bool:
        wanted = name.strip().casefold()
        return wanted in {n.casefold() for n in [self.name, *self.aliases]}

    def account_for(self, channel: str) -> ChannelAccount | None:
        return next((a for a in self.accounts if a.channel == channel), None)
