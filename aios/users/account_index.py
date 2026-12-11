from aios.entities.users.user import User
from aios.storage.collection import Collection


class AccountIndex:
    """Finds the user a channel account belongs to through an index on the users
    collection, added the first time it is needed, instead of a scan of everyone."""

    NAME = "accounts"

    @classmethod
    def user_of(cls, users: Collection[User], channel: str, address: str) -> User | None:
        if not users.has_index(cls.NAME):
            users.index(cls.NAME, lambda u: [cls._key(a.channel, a.address) for a in u.accounts])
        found = users.lookup(cls.NAME, cls._key(channel, address))
        return found[0] if found else None

    @staticmethod
    def _key(channel: str, address: str) -> str:
        return f"{channel}\x1f{address}"
