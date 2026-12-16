from datetime import UTC, datetime, timedelta

from aios.cleanup.storage_cleanup import StorageCleanup
from aios.entities.agents.data_access import DataAccess
from aios.entities.knowledge.storage_source import StorageSource
from aios.renames.rename_kind import RenameKind
from aios.renames.storage_references import StorageReferences
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld


def knowledge(tmp_path) -> KnowledgeWorld:
    w = World()
    return KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)


async def test_cleanup_deletes_only_the_files_of_storages_that_are_gone(tmp_path) -> None:
    k = knowledge(tmp_path)
    s = k.storages
    await s.storage("kept")
    s.put("kept", "a.md", "x")
    s.put("gone", "a.md", "x")
    part = StorageCleanup(s.storages, s.paths, s.remover)
    assert await part.clean(datetime.now(UTC) - timedelta(days=1)) == 0  # too recent
    assert await part.clean(datetime.now(UTC) + timedelta(minutes=1)) == 1
    assert s.paths.existing() == ["kept"]


async def test_a_renamed_storage_takes_its_files_and_its_collections_along(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection("sops", sources=[StorageSource(storage="sops", folder="Released")])
    k.upload("sops", "Released/a.md", "x")
    references = StorageReferences(k.storages.storages, k.collections, k.storages.remover)
    assert references.uses(RenameKind.STORAGE, "sops") == ["knowledge collection sops"]
    await references.apply(RenameKind.STORAGE, "sops", "qms")
    assert (k.storages.paths.files("qms") / "Released" / "a.md").exists()
    source = k.collections.get("sops").sources[0]  # type: ignore[union-attr]
    assert isinstance(source, StorageSource)
    assert (source.storage, source.folder) == ("qms", "Released")


async def test_renaming_an_agent_follows_into_the_storages_that_grant_it(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.storages.storage("reports", agents={"writer": DataAccess.WRITE, "x": DataAccess.READ})
    references = StorageReferences(k.storages.storages, k.collections, k.storages.remover)
    assert references.uses(RenameKind.AGENT, "writer") == ["storage reports"]
    await references.apply(RenameKind.AGENT, "writer", "author")
    assert k.storages.storages.get("reports").agents == {  # type: ignore[union-attr]
        "author": DataAccess.WRITE,
        "x": DataAccess.READ,
    }
