from datetime import timedelta

from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.right_activation import RightActivation
from aios.users.authorizer import Authorizer
from aios.users.right_activations import RightActivations
from tests.fakes.world import World


async def _world() -> tuple[World, Authorizer]:
    w = await World().setup()
    await w.groups.put(
        Group(
            id="owner",
            name="Admins",
            permissions={Permission.ADMINISTER, Permission.CHAT, Permission.MANAGE_AGENTS},
        )
    )
    return w, Authorizer(w.groups, RightActivations(w.right_activations, w.clock))


async def _activate(w: World, *permissions: Permission, hours: int = 1) -> None:
    now = w.clock.now()
    await w.right_activations.put(
        RightActivation(
            id=f"a{len(w.right_activations.all())}",
            user_id="alice",
            permissions=set(permissions),
            reason="to test",
            starts_at=now,
            ends_at=now + timedelta(hours=hours),
            created_at=now,
        )
    )


async def test_a_powerful_right_holds_only_while_activated() -> None:
    w, auth = await _world()
    alice = w.alice
    assert auth.has_eligible(alice, Permission.ADMINISTER)
    assert not auth.has(alice, Permission.ADMINISTER)
    assert not auth.has(alice, Permission.MANAGE_PEOPLE)  # comes only with administer
    assert auth.has(alice, Permission.MANAGE_AGENTS)  # written out: holds always
    assert auth.activatable(alice) == {Permission.ADMINISTER}
    await _activate(w, Permission.ADMINISTER)
    assert auth.has(alice, Permission.ADMINISTER) and auth.has(alice, Permission.MANAGE_PEOPLE)
    assert auth.has(alice, Permission.APPROVE_TEAM)  # through approve, its family
    w.clock.advance(timedelta(hours=1))
    assert not auth.has(alice, Permission.ADMINISTER)


async def test_an_activation_without_the_group_gives_nothing() -> None:
    w, auth = await _world()
    await _activate(w, Permission.ADMINISTER)
    await w.users.put(w.alice.model_copy(update={"group_ids": []}))
    alice = w.users.get("alice")
    assert alice is not None and not auth.has(alice, Permission.ADMINISTER)


async def test_agents_and_tokens_never_hold_a_powerful_right() -> None:
    w, auth = await _world()
    await _activate(w, Permission.ADMINISTER)
    assert Permission.ADMINISTER not in auth.standing_of(w.alice)
    assert Permission.ADMINISTER not in auth.token_rights(w.alice)
    assert Permission.MANAGE_AGENTS in auth.token_rights(w.alice)
