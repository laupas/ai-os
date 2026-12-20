from aios.common.clock import Clock
from aios.entities.users.permission import Permission
from aios.entities.users.right_activation import RightActivation
from aios.storage.collection import Collection


class RightActivations:
    """Which powerful rights a user has switched on now (`RightActivation`)."""

    def __init__(self, activations: Collection[RightActivation], clock: Clock) -> None:
        self._activations = activations
        self._clock = clock

    def current(self, user_id: str) -> RightActivation | None:
        now = self._clock.now()
        running = self._activations.filter(lambda a: a.user_id == user_id and a.active(now))
        return max(running, key=lambda a: a.ends_at, default=None)

    def active_for(self, user_id: str) -> set[Permission]:
        now = self._clock.now()
        granted: set[Permission] = set()
        for activation in self._activations.filter(
            lambda a: a.user_id == user_id and a.active(now)
        ):
            granted |= activation.permissions
        return granted
