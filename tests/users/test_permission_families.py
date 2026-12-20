from aios.entities.users.permission import Permission
from aios.users.permission_families import PermissionFamilies


def test_approve_brings_its_own_and_its_teams() -> None:
    assert PermissionFamilies.members(Permission.APPROVE) == {
        Permission.APPROVE_OWN,
        Permission.APPROVE_TEAM,
    }
    assert PermissionFamilies.members(Permission.APPROVE_OWN) == frozenset()
    assert PermissionFamilies.expand({Permission.APPROVE}) == {
        Permission.APPROVE,
        Permission.APPROVE_OWN,
        Permission.APPROVE_TEAM,
    }


def test_administer_brings_the_family_through_approve() -> None:
    granted = PermissionFamilies.expand({Permission.ADMINISTER})
    assert {Permission.APPROVE_OWN, Permission.APPROVE_TEAM, Permission.MANAGE_SYNC} <= granted


def test_a_right_named_after_another_is_a_family_only_on_purpose() -> None:
    """A new right whose name starts with another's (`chat_history` after `chat`)
    brings nothing unless its family is listed: add it to `FAMILIES`, or rename it."""
    unlisted = {
        (other.value, p.value)
        for p in Permission
        for other in Permission
        if p is not other
        and p.value.startswith(f"{other.value}_")
        and other not in PermissionFamilies.FAMILIES
    }
    assert unlisted == set()
