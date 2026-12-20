from aios.entities.users.permission import Permission
from aios.entities.users.right_activation import RightActivation
from aios.users.right_activations import RightActivations


class AllActivated(RightActivations):
    """Until `enforced`, everyone has activated every powerful right their groups
    give them: the tests of everything but rights on demand act as an administrator
    who has. Enforced, the real activations count (`RightActivations`)."""

    enforced: bool = False

    def current(self, user_id: str) -> RightActivation | None:
        return super().current(user_id)

    def active_for(self, user_id: str) -> set[Permission]:
        return super().active_for(user_id) if self.enforced else set(Permission)
