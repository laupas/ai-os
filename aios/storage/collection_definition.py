import re

from pydantic import BaseModel, ConfigDict

from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.agent_access import AgentAccess


class CollectionDefinition(BaseModel):
    """What a collection stores and how agents may use it."""

    model_config = ConfigDict(arbitrary_types_allowed=True, frozen=True)

    name: str
    former_names: frozenset[str] = frozenset()
    """Names it had before, still found under: an agent's prompt may use them."""
    entity: type[BaseModel]
    agent_access: AgentAccess = AgentAccess.NONE
    agent_writes_need_approval: bool = True
    write_permission: Permission = Permission.APPROVE
    """The right that writes this collection: whoever may write a document of it
    themselves is who approves an agent's write to it. For a collection with an
    owner field this covers the shared documents (with everyone or a team); a
    user's own need no more than chatting."""
    owner_field: str | None = None
    """The field naming whose a document is: a user id (None means shared with every
    user, unless a team field names a team) or a list of user ids. Agents then reach
    only their turn user's documents and shared ones, and every write to a shared
    one asks for approval."""
    name_pattern: re.Pattern[str] | None = None
    """Set: a document's id is a name its writer chooses (a trigger's, which is its
    file), matching this. A new one is never given a random id."""
    team_field: str | None = None
    """With an owner field: the field naming the team a document is shared with (a
    team id, or a list of them). A user sees it when they are in such a team."""

    def visible_to(self, document: BaseModel, user: User) -> bool:
        if self.owner_field is None:
            return True
        if self._teams(document) & set(user.team_ids):
            return True
        owner = getattr(document, self.owner_field)
        if isinstance(owner, list):
            return user.id in owner
        if owner is None:
            return not self.team_scoped(document)
        return owner == user.id

    def is_shared(self, document: BaseModel) -> bool:
        """Shared with every user or with a team: what goes into others' turns."""
        return self.owner_field is not None and getattr(document, self.owner_field) is None

    def team_scoped(self, document: BaseModel) -> bool:
        return bool(self._teams(document))

    def _teams(self, document: BaseModel) -> set[str]:
        if self.team_field is None:
            return set()
        value = getattr(document, self.team_field, None)
        if value is None:
            return set()
        return set(value) if isinstance(value, list) else {value}
