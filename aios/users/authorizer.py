from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.permission_families import PermissionFamilies
from aios.users.right_activations import RightActivations


class Authorizer:
    """Answers which rights a user's groups give them, with what each brings
    (`Permission.implied`, `PermissionFamilies`), in three ways:

    - **eligible** (`eligible_of`): everything their groups give. Counts for what was
      set up and lives on: whom an audience includes, whose standing rule still
      holds, that someone can still administer.
    - **standing** (`standing_of`): without the powerful rights and what only those
      bring. What agents, triggers, workflows and tokens act with.
    - **active** (`permissions_of`, `has`): standing, plus the powerful rights the
      user has activated now (`RightActivations`). What a person acting now has: in
      the console, answering an approval on any channel.

    Without `activations`, no powerful right is ever active."""

    def __init__(
        self, groups: Collection[Group], activations: RightActivations | None = None
    ) -> None:
        self._groups = groups
        self._activations = activations

    def _granted(self, user: User) -> set[Permission]:
        granted: set[Permission] = set()
        for group_id in user.group_ids:
            group = self._groups.get(group_id)
            if group is not None:
                granted |= group.permissions
        return granted

    def eligible_of(self, user: User) -> set[Permission]:
        return PermissionFamilies.expand(self._granted(user))

    def standing_of(self, user: User) -> set[Permission]:
        return PermissionFamilies.expand({p for p in self._granted(user) if not p.powerful})

    def permissions_of(self, user: User) -> set[Permission]:
        """The rights active now."""
        granted = self._granted(user)
        held = {p for p in granted if not p.powerful}
        if self._activations is not None:
            held |= {p for p in granted if p.powerful} & self._activations.active_for(user.id)
        return PermissionFamilies.expand(held)

    def activatable(self, user: User) -> set[Permission]:
        """The powerful rights the user's groups give them, to switch on."""
        return {p for p in self._granted(user) if p.powerful}

    def token_rights(self, user: User) -> set[Permission]:
        """What a user's API token may do: their standing rights. A token lives in a
        program's configuration, where it is easier lost than a browser's sign-in, so
        it never holds a right that controls ai-os."""
        return self.standing_of(user)

    def has(self, user: User | None, permission: Permission) -> bool:
        """Whether the user holds `permission` now."""
        return user is not None and permission in self.permissions_of(user)

    def has_eligible(self, user: User | None, permission: Permission) -> bool:
        return user is not None and permission in self.eligible_of(user)

    def has_standing(self, user: User | None, permission: Permission) -> bool:
        return user is not None and permission in self.standing_of(user)
