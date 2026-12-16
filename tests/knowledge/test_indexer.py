import os

from aios.entities.knowledge.index_state import IndexState
from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.upload_source import UploadSource
from aios.knowledge.knowledge_index import KnowledgeIndex
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.documents import Documents
from tests.knowledge.knowledge_world import KnowledgeWorld


def knowledge(tmp_path) -> KnowledgeWorld:
    w = World()
    return KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)


async def test_a_collection_is_indexed_with_counts_and_its_model(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "dev.md", "# Deviations\nReport a deviation within 24 hours.")
    k.upload("sops", "scope.pdf", Documents.pdf(["Scope", "Training"]))
    status = await k.indexer.run(collection)
    assert status.state is IndexState.READY
    assert (status.documents, status.chunks, status.changed) == (2, 3, 2)
    assert status.model == "fake:one" and status.error is None
    assert k.status.read("sops") == status
    assert status.last_run_at is not None


async def test_only_changed_files_are_read_again(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    k.upload("sops", "b.md", "Inform the quality team.")
    await k.indexer.run(collection)
    embedded = k.embedder.passages_embedded

    again = await k.indexer.run(collection)
    assert again.changed == 0
    assert k.embedder.passages_embedded == embedded

    k.upload("sops", "b.md", "Inform the quality team at once.")
    changed = await k.indexer.run(collection)
    assert changed.changed == 1
    assert k.embedder.passages_embedded == embedded + 1


async def test_a_touched_file_with_the_same_content_is_not_read_again(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    await k.indexer.run(collection)
    embedded = k.embedder.passages_embedded
    path = k.paths.files("sops") / "a.md"
    os.utime(path, ns=(path.stat().st_atime_ns, path.stat().st_mtime_ns + 10**9))
    status = await k.indexer.run(collection)
    assert status.changed == 0
    assert k.embedder.passages_embedded == embedded


async def test_a_removed_file_loses_its_passages(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    k.upload("sops", "b.md", "Something else.")
    await k.indexer.run(collection)
    k.files.delete("sops", "a.md")
    status = await k.indexer.run(collection)
    assert (status.documents, status.chunks, status.changed) == (1, 1, 1)
    assert "upload0/a.md" not in KnowledgeIndex(k.paths.index("sops")).documents()


async def test_an_unreadable_file_is_recorded_and_not_retried_until_it_changes(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "scan.pdf", Documents.pdf([""]))
    first = await k.indexer.run(collection)
    assert [e.document for e in first.errors] == ["scan.pdf"]
    assert "no text" in first.errors[0].error
    second = await k.indexer.run(collection)
    assert second.changed == 0
    assert [e.document for e in second.errors] == ["scan.pdf"]
    assert second.documents == 0


async def test_another_model_gives_every_passage_a_new_vector_without_reading(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.\n\nAnother paragraph.")
    await k.indexer.run(collection)
    k.embedder.model = "fake:two"
    status = await k.indexer.run(collection)
    assert status.model == "fake:two"
    assert status.changed == 0
    assert KnowledgeIndex(k.paths.index("sops")).model() == "fake:two"


async def test_without_a_model_the_index_holds_text_only_and_says_so(tmp_path) -> None:
    k = knowledge(tmp_path)
    k.embedder.available = False
    collection = await k.collection()
    k.upload("sops", "a.md", "Report deviations.")
    status = await k.indexer.run(collection)
    assert status.model is None
    assert "keywords only" in (status.error or "")
    ids, vectors = KnowledgeIndex(k.paths.index("sops")).vectors()
    assert len(ids) == 0
    # Once a model is there, the next run gives the passages their vectors.
    k.embedder.available = True
    await k.indexer.run(collection)
    ids, vectors = KnowledgeIndex(k.paths.index("sops")).vectors()
    assert len(ids) == 1


async def test_a_source_that_cannot_be_read_keeps_what_it_indexed(tmp_path) -> None:
    k = knowledge(tmp_path)
    folder = tmp_path / "mnt" / "sops"
    folder.mkdir(parents=True)
    (folder / "a.md").write_text("Report deviations.")
    collection = await k.collection(sources=[PathSource(path=str(folder))])
    await k.indexer.run(collection)
    folder.rename(tmp_path / "mnt" / "gone")
    status = await k.indexer.run(collection)
    assert status.documents == 1
    assert "no such folder" in status.errors[0].error


async def test_a_failed_run_is_recorded_and_keeps_the_index(tmp_path) -> None:
    k = knowledge(tmp_path)
    collection = await k.collection(sources=[UploadSource()])
    k.upload("sops", "a.md", "Report deviations.")
    await k.indexer.run(collection)

    async def broken(texts):
        raise RuntimeError("the embedding service is down")

    k.embedder.passages = broken  # type: ignore[method-assign]
    k.upload("sops", "b.md", "New text.")
    status = await k.indexer.run(collection)
    assert status.state is IndexState.FAILED
    assert "down" in (status.error or "")
    assert KnowledgeIndex(k.paths.index("sops")).counts() == (1, 1)
