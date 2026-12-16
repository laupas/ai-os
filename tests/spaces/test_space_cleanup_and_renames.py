from datetime import UTC, datetime, timedelta

from aios.cleanup.space_cleanup import SpaceCleanup
from aios.entities.agents.data_access import DataAccess
from aios.entities.knowledge.space_source import SpaceSource
from aios.renames.rename_kind import RenameKind
from aios.renames.space_references import SpaceReferences
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld


def knowledge(tmp_path) -> KnowledgeWorld:
    w = World()
    return KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)


async def test_cleanup_deletes_only_the_files_of_spaces_that_are_gone(tmp_path) -> None:
    k = knowledge(tmp_path)
    s = k.spaces
    await s.space("kept")
    s.put("kept", "a.md", "x")
    s.put("gone", "a.md", "x")
    part = SpaceCleanup(s.spaces, s.paths, s.remover)
    assert await part.clean(datetime.now(UTC) - timedelta(days=1)) == 0  # too recent
    assert await part.clean(datetime.now(UTC) + timedelta(minutes=1)) == 1
    assert s.paths.existing() == ["kept"]


async def test_a_renamed_space_takes_its_files_and_its_collections_along(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.collection("sops", sources=[SpaceSource(space="sops", folder="Released")])
    k.upload("sops", "Released/a.md", "x")
    references = SpaceReferences(k.spaces.spaces, k.collections, k.spaces.remover)
    assert references.uses(RenameKind.SPACE, "sops") == ["knowledge collection sops"]
    await references.apply(RenameKind.SPACE, "sops", "qms")
    assert (k.spaces.paths.files("qms") / "Released" / "a.md").exists()
    source = k.collections.get("sops").sources[0]  # type: ignore[union-attr]
    assert isinstance(source, SpaceSource)
    assert (source.space, source.folder) == ("qms", "Released")


async def test_renaming_an_agent_follows_into_the_spaces_that_grant_it(tmp_path) -> None:
    k = knowledge(tmp_path)
    await k.spaces.space("reports", agents={"writer": DataAccess.WRITE, "x": DataAccess.READ})
    references = SpaceReferences(k.spaces.spaces, k.collections, k.spaces.remover)
    assert references.uses(RenameKind.AGENT, "writer") == ["space reports"]
    await references.apply(RenameKind.AGENT, "writer", "author")
    assert k.spaces.spaces.get("reports").agents == {  # type: ignore[union-attr]
        "author": DataAccess.WRITE,
        "x": DataAccess.READ,
    }
