import asyncio
import threading
from datetime import timedelta

from aios.entities.knowledge.index_state import IndexState
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld


async def test_a_new_collection_is_indexed_at_once_and_then_on_the_schedule(tmp_path) -> None:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    assert k.job.due(collection)
    await k.job.tick()
    assert k.status.read("sops").state is IndexState.READY
    assert not k.job.due(collection)
    w.clock.advance(timedelta(hours=1, minutes=1))
    assert k.job.due(collection)


async def test_a_run_cut_off_by_a_restart_or_another_model_is_due(tmp_path) -> None:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    collection = await k.collection()
    await k.job.tick()
    k.status.write("sops", k.status.read("sops").model_copy(update={"state": IndexState.INDEXING}))
    assert k.job.due(collection)
    await k.job.tick()
    k.embedder.model = "fake:two"
    assert k.job.due(collection)


async def test_a_switched_off_collection_is_left_alone(tmp_path) -> None:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    await k.collection(enabled=False)
    await k.job.tick()
    assert k.status.read("sops").state is IndexState.NEVER


async def test_reindex_now_runs_in_the_background_and_removing_waits_for_it(tmp_path) -> None:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    k.job.reindex_now(collection)
    assert k.job.queued("sops")
    await k.job.wait("sops")
    assert k.status.read("sops").documents == 1
    await k.collections.delete("sops")
    await k.job.remove("sops")
    assert not k.paths.folder("sops").exists()


async def test_asking_again_during_a_run_runs_once_more_afterwards(tmp_path) -> None:
    """Uploads arriving while a run lists the files: that run misses them, so one
    more must follow, or they wait for the next cron slot."""
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    collection = await k.collection()
    listed, release = threading.Event(), threading.Event()
    original = k.sources.list

    def slow(c):  # type: ignore[no-untyped-def]
        listing = original(c)
        listed.set()
        release.wait(5)
        return listing

    k.sources.list = slow  # type: ignore[method-assign]
    k.job.reindex_now(collection)
    await asyncio.to_thread(listed.wait, 5)
    for name in ("a.md", "b.md", "c.md"):
        k.upload("sops", name, f"Report deviations, {name}.")
        k.job.reindex_now(collection)
    release.set()
    await k.job.wait("sops")
    assert k.status.read("sops").documents == 3
    assert not k.job.queued("sops")
