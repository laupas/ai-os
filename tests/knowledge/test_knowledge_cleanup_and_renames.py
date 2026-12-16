from datetime import UTC, datetime, timedelta

from aios.cleanup.knowledge_cleanup import KnowledgeCleanup
from aios.entities.embeds.embed import Embed
from aios.renames.embed_references import EmbedReferences
from aios.renames.knowledge_references import KnowledgeReferences
from aios.renames.rename_kind import RenameKind
from aios.storage.collection import Collection
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld


def knowledge(tmp_path) -> KnowledgeWorld:
    w = World()
    return KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)


async def test_cleanup_deletes_only_the_data_of_collections_that_are_gone(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection("kept")
    k.paths.folder("kept").mkdir(parents=True)
    k.paths.folder("gone").mkdir(parents=True)
    part = KnowledgeCleanup(k.collections, k.paths, k.remover)
    assert await part.clean(datetime.now(UTC) - timedelta(days=1)) == 0  # too recent
    assert await part.clean(datetime.now(UTC) + timedelta(minutes=1)) == 1
    assert k.paths.existing() == ["kept"]


async def test_renaming_an_agent_follows_into_the_collections_that_grant_it(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection("sops", agents=["helpdesk", "other"])
    references = KnowledgeReferences(k.collections, k.remover)
    assert references.uses(RenameKind.AGENT, "helpdesk") == ["knowledge collection sops"]
    await references.apply(RenameKind.AGENT, "helpdesk", "qms-helpdesk")
    assert k.collections.get("sops").agents == ["qms-helpdesk", "other"]  # type: ignore[union-attr]


async def test_a_renamed_collection_takes_its_data_and_its_embeds_along(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection("sops")
    k.paths.folder("sops").mkdir(parents=True)
    (k.paths.folder("sops") / "status.json").write_text("{}")
    embeds: Collection[Embed] = k.embeds
    await embeds.put(
        Embed(
            id="qms",
            title="QMS",
            agent="helpdesk",
            allowed_origins=["https://x.example"],
            knowledge=["sops"],
        )
    )
    await KnowledgeReferences(k.collections, k.remover).apply(
        RenameKind.KNOWLEDGE, "sops", "qms-sops"
    )
    assert (k.paths.folder("qms-sops") / "status.json").exists()
    assert not k.paths.folder("sops").exists()
    references = EmbedReferences(embeds)
    assert references.uses(RenameKind.KNOWLEDGE, "sops") == ["embedded chat qms"]
    await references.apply(RenameKind.KNOWLEDGE, "sops", "qms-sops")
    assert embeds.get("qms").knowledge == ["qms-sops"]  # type: ignore[union-attr]
    # An agent rename still only touches the embed's agent.
    await references.apply(RenameKind.AGENT, "helpdesk", "desk")
    assert embeds.get("qms").agent == "desk"  # type: ignore[union-attr]
