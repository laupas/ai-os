from datetime import timedelta

from aios.entities.memories.consolidation_outcome import ConsolidationOutcome
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.user import User
from tests.consolidation.harness import Harness


async def test_it_is_off_by_default(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    h.config = h.config.model_copy(update={"enabled": False})
    await h.chat("c1", "alice", "hello", "hi")

    await h.job.tick()
    h.world.clock.advance(timedelta(days=2))
    await h.job.tick()

    assert h.engine.requests == [] and h.passes.all() == []
    assert h.job.status()["enabled"] is False


async def test_switched_on_it_waits_for_the_next_slot_then_runs_each_user(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "alice", "hello", "hi")
    h.engine.plan(add=[])

    await h.job.tick()  # arms
    assert h.passes.all() == []
    status = h.job.status()
    assert status["next_run_at"] is not None

    h.world.clock.advance(timedelta(days=1))
    await h.job.tick()

    outcomes = {p.user_id: p.outcome for p in h.passes.all()}
    assert outcomes == {
        "alice": ConsolidationOutcome.NOTHING,
        "bob": ConsolidationOutcome.SKIPPED,  # nothing new, no turn
    }
    assert len(h.engine.requests) == 1
    users = {u["user_id"]: u for u in h.job.status()["users"]}
    assert users["alice"]["last"]["outcome"] == "nothing"


async def test_only_people_who_chat_and_never_an_embed_guest(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.world.users.put(User(id="carol", name="Carol"))  # no group, no chat
    await h.world.users.put(
        User(
            id="guest",
            name="Guest",
            group_ids=["member"],
            accounts=[ChannelAccount(channel="embed", address="site")],
        )
    )

    assert {u.id for u in h.job.eligible()} == {"alice", "bob"}
