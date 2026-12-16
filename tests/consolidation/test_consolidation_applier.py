from datetime import timedelta

import pytest

from aios.consolidation.consolidation_refused import ConsolidationRefused
from aios.entities.memories.consolidation_status import ConsolidationStatus
from tests.consolidation.harness import Harness


async def _applied(h: Harness, **plan: object):  # type: ignore[no-untyped-def]
    await h.opt_in("alice")
    await h.chat("c1", "alice", "something new", "ok")
    h.engine.plan(**plan)
    return await h.run()


async def test_undoing_a_merge_puts_every_memory_back_as_it_was(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    a = await h.memory("a", "Anna is the CFO", subject="Anna")
    b = await h.memory("b", "Anna's phone is +41790000000", subject="Anna Meier")
    run = await _applied(h, merge=[{"ids": ["a", "b"], "subject": "Anna", "text": "merged"}])

    done = await h.applier.undo(run, run.changes[0], h.user("alice"))

    assert done.status is ConsolidationStatus.UNDONE and done.decided_by == "alice"
    assert h.memories.get("a") == a and h.memories.get("b") == b
    stored = h.passes.get(run.id)
    assert stored is not None and stored.changes[0].status is ConsolidationStatus.UNDONE


async def test_undo_is_refused_once_the_merged_memory_was_edited(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.memory("a", "x")
    await h.memory("b", "y")
    run = await _applied(h, merge=[{"ids": ["a", "b"], "text": "x and y"}])
    merged = h.memories.get("a")
    assert merged is not None
    edited = merged.model_copy(update={"text": "edited", "updated_at": h.world.clock.now()})
    await h.memories.put(edited)

    with pytest.raises(ConsolidationRefused):
        await h.applier.undo(run, run.changes[0], h.user("alice"))
    assert h.memories.get("a") == edited and h.memories.get("b") is None


async def test_a_decided_change_is_not_decided_twice(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("c1", "alice", "hello", "hi")
    h.engine.plan(add=[{"text": "Likes hiking"}])
    run = await h.run()
    alice = h.user("alice")

    await h.applier.reject(run, run.changes[0], alice)

    with pytest.raises(ConsolidationRefused):
        await h.applier.apply(run, run.changes[0], by=alice)
    with pytest.raises(ConsolidationRefused):
        await h.applier.undo(run, run.changes[0], alice)
    assert h.memories.all() == []


async def test_after_keep_days_versions_go_waiting_changes_expire_and_old_passes_go(
    tmp_path,
) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.memory("tea", "Likes tea")
    applied = await _applied(h, remove=[{"id": "tea"}])
    await h.world.users.put(h.user("alice").model_copy(update={"memory_auto_apply": False}))
    await h.chat("c2", "alice", "more", "ok")
    h.engine.plan(add=[{"text": "Likes hiking"}])
    pending = await h.run()
    assert len(h.versions.all()) == 1

    h.world.clock.advance(timedelta(days=31))
    await h.job.run_now()

    assert h.versions.all() == []
    assert h.passes.get(applied.id) is None  # older, and not her latest
    latest = [p for p in h.passes.all() if p.id != pending.id]
    kept = h.passes.get(pending.id)
    assert kept is None or kept.changes[0].status is ConsolidationStatus.EXPIRED
    assert all(p.user_id in ("alice", "bob") for p in latest)
    with pytest.raises(ConsolidationRefused):
        await h.applier.undo(applied, applied.changes[0], h.user("alice"))
