from aios.entities.users.permission import Permission


class PermissionFamilies:
    """Rights that bring others by name: whoever holds a family's right holds every
    right named `<it>_…` (`approve` brings `approve_own` and `approve_team`). Only
    the rights listed here are families, so a new right whose name happens to start
    with another's brings nothing unless it is added (a test keeps that deliberate)."""

    FAMILIES: frozenset[Permission] = frozenset({Permission.APPROVE})

    @classmethod
    def members(cls, permission: Permission) -> frozenset[Permission]:
        if permission not in cls.FAMILIES:
            return frozenset()
        prefix = f"{permission.value}_"
        return frozenset(p for p in Permission if p.value.startswith(prefix))

    @classmethod
    def all(cls) -> dict[Permission, frozenset[Permission]]:
        return {family: cls.members(family) for family in sorted(cls.FAMILIES)}

    @classmethod
    def expand(cls, permissions: set[Permission]) -> set[Permission]:
        """`permissions` with what they bring: `Permission.implied`, then the
        families of all of those."""
        granted = set(permissions)
        for permission in list(granted):
            granted |= permission.implied
        for permission in list(granted):
            granted |= cls.members(permission)
        return granted
