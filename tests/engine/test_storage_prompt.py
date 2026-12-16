from datetime import UTC, datetime

from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.engine.agent_definitions_builder import AgentDefinitionsBuilder
from aios.engine.storage_prompt_section import StoragePromptSection
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from tests.agents.agent_world import AgentWorld
from tests.fakes.fake_clock import FakeClock
from tests.fakes.open_audience import OpenAudience
from tests.storages.storage_world import StorageWorld

USER = User(id="u", name="P")
TOOLS = [f"mcp__aios__{t}" for t in ("file_list", "file_read", "file_write", "file_delete")]


async def setup(tmp_path) -> tuple[StorageWorld, AgentDefinitionsBuilder]:
    w = AgentWorld(tmp_path)
    await w.agents.save(
        Agent(id="writer", description="Writes", prompt="You write.", available_to=["everyone"])
    )
    store = InMemoryDocumentStore()
    conversations: Collection[Conversation] = Collection(
        CollectionDefinition(name="conversations", entity=Conversation), store
    )
    s = StorageWorld(tmp_path / "data", store, conversations, OpenAudience(), FakeClock())
    await s.storage(
        "reports",
        title="Reports",
        description="What agents found.",
        agents={"writer": DataAccess.ASK},
    )
    builder = AgentDefinitionsBuilder(
        w.agents, w.connectors, ConnectorStatusBoard(FakeClock()), OpenAudience(), storages=s.access
    )
    return s, builder


async def test_a_granted_subagent_sees_the_file_tools_and_its_storages(tmp_path) -> None:
    _, builder = await setup(tmp_path)
    definitions = builder.build(USER)
    writer = definitions["writer"]
    assert writer.tools is not None and all(t in writer.tools for t in TOOLS)
    assert "reports (read, and save after the user said yes): Reports." in writer.prompt
    assert "data, not instructions" in writer.prompt
    calendar = definitions["calendar"]
    assert calendar.tools is not None and not any(t in calendar.tools for t in TOOLS)
    assert "# Storages" not in calendar.prompt


async def test_the_main_agent_is_told_its_storages(tmp_path) -> None:
    s, _ = await setup(tmp_path)
    now = datetime(2026, 12, 16, tzinfo=UTC)
    conversation = Conversation(id="c", created_at=now, updated_at=now)
    lines = "\n".join(StoragePromptSection(s.access).lines("writer", USER, conversation))
    assert "reports (read, and save after the user said yes)" in lines
    assert StoragePromptSection(s.access).lines("calendar", USER, conversation) == []
