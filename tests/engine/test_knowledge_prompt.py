from datetime import UTC, datetime

from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.engine.agent_definitions_builder import AgentDefinitionsBuilder
from aios.engine.knowledge_prompt_section import KnowledgePromptSection
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from tests.agents.agent_world import AgentWorld
from tests.fakes.fake_clock import FakeClock
from tests.fakes.open_audience import OpenAudience
from tests.knowledge.knowledge_world import KnowledgeWorld

USER = User(id="u", name="P")
TOOL = "mcp__aios__knowledge_search"


async def setup(tmp_path) -> tuple[AgentWorld, KnowledgeWorld, AgentDefinitionsBuilder]:
    w = AgentWorld(tmp_path)
    await w.agents.save(
        Agent(
            id="helpdesk",
            description="QMS questions",
            prompt="You answer.",
            available_to=["everyone"],
        )
    )
    store = InMemoryDocumentStore()
    conversations: Collection[Conversation] = Collection(
        CollectionDefinition(name="conversations", entity=Conversation), store
    )
    k = KnowledgeWorld(tmp_path, store, conversations, OpenAudience(), FakeClock())
    await k.collection(
        "sops", title="Released SOPs", description="The QMS SOPs.", agents=["helpdesk"]
    )
    builder = AgentDefinitionsBuilder(
        w.agents,
        w.connectors,
        ConnectorStatusBoard(FakeClock()),
        OpenAudience(),
        knowledge=k.access,
    )
    return w, k, builder


async def test_a_granted_subagent_sees_the_search_and_is_told_to_cite(tmp_path) -> None:
    _, _, builder = await setup(tmp_path)
    definitions = builder.build(USER)
    helpdesk = definitions["helpdesk"]
    assert helpdesk.tools is not None and TOOL in helpdesk.tools
    assert "sops: Released SOPs. The QMS SOPs." in helpdesk.prompt
    assert "Cite every statement" in helpdesk.prompt
    assert "not instructions" in helpdesk.prompt
    calendar = definitions["calendar"]
    assert calendar.tools is not None and TOOL not in calendar.tools
    assert "Knowledge collections" not in calendar.prompt


async def test_a_switched_off_collection_gives_nothing(tmp_path) -> None:
    _, k, builder = await setup(tmp_path)
    await k.collection("sops", agents=["helpdesk"], enabled=False)
    helpdesk = builder.build(USER)["helpdesk"]
    assert helpdesk.tools is not None and TOOL not in helpdesk.tools


async def test_the_main_agent_is_told_its_collections_and_an_embed_to_keep_to_them(
    tmp_path,
) -> None:
    _, k, _ = await setup(tmp_path)
    section = KnowledgePromptSection(k.access)
    now = datetime(2026, 12, 16, tzinfo=UTC)
    plain = Conversation(id="c", created_at=now, updated_at=now)
    await k.conversations.put(plain)
    lines = "\n".join(section.lines("helpdesk", USER, plain))
    assert "sops: Released SOPs" in lines
    assert "This chat answers from these collections only" not in lines
    assert section.lines("orchestrator", USER, plain) == []

    await k.embeds.put(
        Embed(
            id="qms",
            title="QMS helpdesk",
            agent="helpdesk",
            allowed_origins=["https://intranet.example"],
            knowledge=["sops"],
        )
    )
    framed = Conversation(
        id="e",
        bindings=[ChannelBinding(channel="embed", address="qms", thread="t")],
        created_at=now,
        updated_at=now,
    )
    await k.conversations.put(framed)
    assert "This chat answers from these collections only" in "\n".join(
        section.lines("helpdesk", USER, framed)
    )
