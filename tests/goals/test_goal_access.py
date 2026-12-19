from aios.entities.users.permission import Permission
from aios.users.acting_user import ActingUser
from tests.goals.goal_bench import GoalBench


def _as(user, *rights: Permission) -> ActingUser:  # type: ignore[no-untyped-def]
    return ActingUser(user=user, permissions={Permission.CHAT, *rights})


async def test_a_goal_is_its_owners_and_its_makers() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(owner="user:carol", by="alice")
    carol, alice, bob = bench.carol, bench.world.alice, bench.world.bob

    assert bench.access.sees(_as(carol), goal) and bench.access.changes(_as(carol), goal)
    # Its maker, even without a right to everyone's goals.
    assert bench.access.sees(_as(alice), goal) and bench.access.changes(_as(alice), goal)
    assert not bench.access.sees(_as(bob), goal)
    assert not bench.access.changes(_as(bob), goal)


async def test_a_teams_goal_is_every_members() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(owner="team:home", by="carol")

    assert bench.access.changes(_as(bench.world.bob), goal)  # in the team
    assert not bench.access.sees(_as(bench.dora), goal)  # not in it


async def test_view_goals_sees_everyones_but_changes_none() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(by="carol")
    viewer = _as(bench.world.bob, Permission.VIEW_GOALS)

    assert bench.access.sees(viewer, goal)
    assert not bench.access.changes(viewer, goal)


async def test_manage_goals_sees_and_changes_everyones() -> None:
    bench = await GoalBench().setup()
    goal = await bench.goal(by="carol")
    manager = _as(bench.world.bob, Permission.MANAGE_GOALS)

    assert bench.access.sees(manager, goal) and bench.access.changes(manager, goal)


async def test_administer_brings_both_goal_rights() -> None:
    assert {Permission.VIEW_GOALS, Permission.MANAGE_GOALS} <= Permission.ADMINISTER.implied
    assert not Permission.VIEW_GOALS.powerful and not Permission.MANAGE_GOALS.powerful
    bench = await GoalBench().setup()
    goal = await bench.goal(by="carol")
    # Alice is an administrator through her group; a turn of hers acts with that.
    assert bench.access.changes(bench.access.acting(bench.world.alice), goal)
    assert not bench.access.sees(bench.access.acting(bench.world.bob), goal)
