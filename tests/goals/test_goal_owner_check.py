from aios.goals.goal_owner_verdict import GoalOwnerVerdict
from tests.goals.goal_bench import GoalBench


async def test_a_goal_for_oneself_or_ones_team_is_free() -> None:
    bench = await GoalBench().setup()
    carol = bench.carol

    mine = bench.owners.decide(carol, "")
    team = bench.owners.decide(carol, "team:home")
    by_name = bench.owners.decide(carol, "Home")

    assert (mine.verdict, mine.owner_user_id) == (GoalOwnerVerdict.FREE, "carol")
    assert (team.verdict, team.owner_team_id) == (GoalOwnerVerdict.FREE, "home")
    assert (by_name.verdict, by_name.owner_team_id) == (GoalOwnerVerdict.FREE, "home")


async def test_a_goal_for_a_trusted_recipient_is_free_like_a_message() -> None:
    bench = await GoalBench().setup()

    decision = bench.owners.decide(bench.carol, "Dora")

    assert (decision.verdict, decision.owner_user_id) == (GoalOwnerVerdict.FREE, "dora")


async def test_a_goal_for_anyone_else_needs_an_approver() -> None:
    bench = await GoalBench().setup()

    other = bench.owners.decide(bench.dora, "Carol")
    by_id = bench.owners.decide(bench.dora, "user:carol")
    alias = bench.owners.decide(bench.dora, "Edi")  # Bob's alias
    # Alice's group holds every right, trusted_recipient too: free, like a message.
    admin = bench.owners.decide(bench.carol, "Alice")

    assert (other.verdict, other.owner_user_id) == (GoalOwnerVerdict.ASK, "carol")
    assert (by_id.verdict, by_id.owner_user_id) == (GoalOwnerVerdict.ASK, "carol")
    assert (alias.verdict, alias.owner_user_id) == (GoalOwnerVerdict.ASK, "bob")
    assert admin.verdict is GoalOwnerVerdict.FREE


async def test_a_goal_for_a_team_one_is_not_in_needs_an_approver_unless_all_are_trusted() -> None:
    bench = await GoalBench().setup()

    # Bob, in `home`, holds no trusted_recipient: Dora may not give it a goal unasked.
    decision = bench.owners.decide(bench.dora, "team:home")

    assert (decision.verdict, decision.owner_team_id) == (GoalOwnerVerdict.ASK, "home")


async def test_nobody_by_that_name_is_refused() -> None:
    bench = await GoalBench().setup()

    for name in ("Zoe", "team:nope", "user:nope"):
        decision = bench.owners.decide(bench.carol, name)
        assert decision.verdict is GoalOwnerVerdict.REFUSED
        assert decision.reason
