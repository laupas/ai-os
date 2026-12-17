from aios.knowledge.fts_query import FtsQuery
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld

DEVIATIONS = """# SOP_QMS_DEV_001 Deviation Management

## 4 Reporting
A deviation must be reported to Quality Assurance within 24 hours of discovery.

## 5 Classification
Minor, major and critical classes are assigned by the QA reviewer.
"""
TRAINING = """# SOP_QMS_EDE_001 Training

## 3 Records
Every employee keeps their training records in the LMS.
"""


async def indexed(tmp_path) -> KnowledgeWorld:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    collection = await k.collection()
    k.upload("sops", "SOP_QMS_DEV_001.md", DEVIATIONS)
    k.upload("sops", "SOP_QMS_EDE_001.md", TRAINING)
    await k.indexer.run(collection)
    return k


async def test_a_document_number_is_found_by_its_words(tmp_path) -> None:
    k = await indexed(tmp_path)
    result = await k.search.search("sops", "SOP_QMS_EDE_001")
    assert result.hits[0].chunk.name == "SOP_QMS_EDE_001.md"
    assert result.hits[0].by_keyword


async def test_a_question_worded_unlike_the_text_is_found_by_meaning(tmp_path) -> None:
    k = await indexed(tmp_path)
    result = await k.search.search("sops", "how quickly must I tell someone about a mistake")
    top = result.hits[0]
    assert top.chunk.section == "4 Reporting"
    assert top.by_meaning
    assert result.keyword_only is None


async def test_a_hit_carries_what_its_citation_needs(tmp_path) -> None:
    k = await indexed(tmp_path)
    hit = (await k.search.search("sops", "classification reviewer")).hits[0]
    assert hit.chunk.name == "SOP_QMS_DEV_001.md"
    assert hit.chunk.section == "5 Classification"
    assert "QA reviewer" in hit.chunk.text


async def test_another_model_than_the_index_falls_back_to_keywords_and_says_so(tmp_path) -> None:
    k = await indexed(tmp_path)
    k.embedder.model = "fake:other"
    result = await k.search.search("sops", "training records")
    assert result.hits
    assert "reindex" in (result.keyword_only or "")
    assert not any(h.by_meaning for h in result.hits)


async def test_a_failing_embedding_service_still_answers_by_keywords(tmp_path) -> None:
    k = await indexed(tmp_path)
    k.embedder.fail = True
    result = await k.search.search("sops", "training records")
    assert result.hits and "failed" in (result.keyword_only or "")


async def test_a_collection_never_indexed_answers_nothing(tmp_path) -> None:
    w = World()
    k = KnowledgeWorld(tmp_path, w.store, w.conversations, OpenAudience(), w.clock)
    assert (await k.search.search("nothing", "anything")).hits == []


def test_the_query_is_quoted_so_nothing_in_it_is_fts_syntax() -> None:
    # Single letters say nothing and are left out; digits are kept.
    assert FtsQuery.of('NEAR(a b) "x" OR col:yes 4') == '"NEAR" OR "col" OR "yes" OR "4"'
    assert FtsQuery.of("SOP_QMS_DEV_001?") == '"SOP_QMS_DEV_001"'
    assert FtsQuery.of("   ") == ""


def test_common_words_are_left_out_of_the_keywords_unless_nothing_else_is_left() -> None:
    assert FtsQuery.of("Where are my training records?") == '"training" OR "records"'
    assert FtsQuery.of("Wie muss ich eine Abweichung melden") == '"Abweichung" OR "melden"'
    assert FtsQuery.of("who is it") == '"who" OR "is" OR "it"'
