from collections.abc import Callable

from aios.entities.users.language import Language
from aios.entities.users.user import User


class UserLanguage:
    """The language ai-os uses with a user: their own choice, else the installation's
    (`language` in aios.yaml, as it is now). Someone unknown gets the installation's."""

    def __init__(self, default: Callable[[], Language]) -> None:
        self._default = default

    def of(self, user: User | None) -> Language:
        if user is not None and user.language is not None:
            return user.language
        return self._default()

    def default(self) -> Language:
        return self._default()
