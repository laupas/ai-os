from datetime import UTC, datetime

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.repo_agent_reader import RepoAgentReader
from aios.common.clock import Clock
from aios.config.app_config_loader import AppConfigLoader
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.engine.opening_prompt_section import OpeningPromptSection
from aios.engine.system_prompt_builder import SystemPromptBuilder
from aios.engine.turn_request import TurnRequest
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.conversations.opening_message import OpeningMessage
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_kind import MemoryKind
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from tests.fakes.open_audience import OpenAudience


class _Clock(Clock):
    def now(self) -> datetime:
        return datetime(2026, 10, 9, 12, 0, tzinfo=UTC)


async def test_prompt_has_local_time_and_shared_and_own_preferences(tmp_path) -> None:
    (tmp_path / "orchestrator.md").write_text("---\nname: orchestrator\n---\nYou are ai-os.\n")
    store = InMemoryDocumentStore()
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), store
    )
    stored: Collection[Agent] = Collection(CollectionDefinition(name="agents", entity=Agent), store)
    for agent in RepoAgentReader(tmp_path).read():
        await stored.put(agent)
    agents = AgentCatalog(stored, OpenAudience())
    await memories.put(Memory(id="1", kind=MemoryKind.PREFERENCE, subject="Signoff", text="P."))
    await memories.put(Memory(id="2", kind=MemoryKind.NOTE, text="secret journal"))
    await memories.put(Memory(id="3", kind=MemoryKind.PREFERENCE, user_id="u1", text="Mine."))
    await memories.put(Memory(id="4", kind=MemoryKind.PREFERENCE, user_id="u2", text="Bob's."))
    builder = SystemPromptBuilder(
        agents, _Clock(), lambda: "Europe/Zurich", MemoryPromptSection(memories)
    )
    now = datetime(2026, 10, 9, tzinfo=UTC)
    prompt = builder.build(
        TurnRequest(
            conversation=Conversation(id="c", created_at=now, updated_at=now),
            user=User(id="u1", name="Alice"),
            binding=ChannelBinding(channel="slack", address="D1", thread="1"),
            text="hi",
        )
    )
    assert prompt.startswith("You are ai-os.")
    assert "Friday 2026-10-09 14:00 (Europe/Zurich)" in prompt
    assert "- Signoff: P." in prompt and "secret journal" not in prompt
    assert "## Alice's own\n- Mine." in prompt and "Bob's." not in prompt
    assert "user id u1" in prompt and "address D1" in prompt
    assert "read aloud" not in prompt


async def test_a_spoken_turn_asks_for_a_reply_written_for_listening(tmp_path) -> None:
    (tmp_path / "orchestrator.md").write_text("---\nname: orchestrator\n---\nYou are ai-os.\n")
    store = InMemoryDocumentStore()
    stored: Collection[Agent] = Collection(CollectionDefinition(name="agents", entity=Agent), store)
    for agent in RepoAgentReader(tmp_path).read():
        await stored.put(agent)
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), store
    )
    builder = SystemPromptBuilder(
        AgentCatalog(stored, OpenAudience()),
        _Clock(),
        lambda: "Europe/Zurich",
        MemoryPromptSection(memories),
    )
    now = datetime(2026, 10, 9, tzinfo=UTC)
    prompt = builder.build(
        TurnRequest(
            conversation=Conversation(id="c", created_at=now, updated_at=now),
            user=User(id="u1", name="Alice"),
            binding=ChannelBinding(channel="web", address="a@example.com", thread="1"),
            text="hi",
            voice=True,
        )
    )
    assert "Alice is speaking, not typing" in prompt
    assert "read aloud" in prompt


def test_config_keeps_env_references_in_mcp_servers(tmp_path, monkeypatch) -> None:
    # They are copied into the connectors and must not carry the secret itself.
    monkeypatch.setenv("GMAIL_DIR", "/data/google")
    (tmp_path / "config.yaml").write_text(
        "mcp_servers:\n  gmail: {command: npx, env: {P: '${GMAIL_DIR}/keys.json'}}\n"
    )
    config = AppConfigLoader(tmp_path / "config.yaml").load()
    assert config.mcp_servers["gmail"]["env"]["P"] == "${GMAIL_DIR}/keys.json"


async def test_people_and_topics_are_listed_and_given_in_full_when_named() -> None:
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), InMemoryDocumentStore()
    )
    await memories.put(Memory(id="1", kind=MemoryKind.PERSON, subject="Anna", text="Sister."))
    await memories.put(Memory(id="2", kind=MemoryKind.TOPIC, subject="Roof", text="Due May."))
    await memories.put(
        Memory(id="3", kind=MemoryKind.PERSON, user_id="u2", subject="Eve", text=".")
    )
    await memories.put(Memory(id="4", kind=MemoryKind.NOTE, subject="Diary", text="private"))
    section = MemoryPromptSection(memories)
    alice = User(id="u1", name="Alice")

    lines = "\n".join(section.lines(alice, "When is anna's birthday?"))
    assert "- People: Anna" in lines and "- Topics: Roof" in lines
    assert "Eve" not in lines and "Diary" not in lines
    assert "- Anna: Sister." in lines and "Due May." not in lines
    # A name inside another word is not a mention.
    assert "Sister." not in "\n".join(section.lines(alice, "Annabelle called"))


async def test_an_anonymous_visitor_gets_no_memories(tmp_path) -> None:
    (tmp_path / "orchestrator.md").write_text("---\nname: orchestrator\n---\nYou are ai-os.\n")
    store = InMemoryDocumentStore()
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), store
    )
    stored: Collection[Agent] = Collection(CollectionDefinition(name="agents", entity=Agent), store)
    for agent in RepoAgentReader(tmp_path).read():
        await stored.put(agent)
    await memories.put(Memory(id="1", kind=MemoryKind.PREFERENCE, user_id="g", text="A secret."))
    builder = SystemPromptBuilder(
        AgentCatalog(stored, OpenAudience()), _Clock(), lambda: "UTC", MemoryPromptSection(memories)
    )
    now = datetime(2026, 10, 9, tzinfo=UTC)
    context = ConversationContext(source="the embedded chat FAQ (faq)", visitor="abc")
    prompt = builder.build(
        TurnRequest(
            conversation=Conversation(id="c", created_at=now, updated_at=now, context=context),
            user=User(id="g", name="Guest"),
            binding=ChannelBinding(channel="embed", address="faq", thread="1"),
            text="hi",
        )
    )
    assert "A secret." not in prompt and "embedded chat FAQ" in prompt


def test_a_conversation_opened_by_a_sent_message_says_so() -> None:
    now = datetime(2026, 12, 9, tzinfo=UTC)
    opening = OpeningMessage(
        text="Review the offer?", sender_id="u1", sender_name="Ann", via="teams"
    )
    lines = OpeningPromptSection().lines(
        Conversation(id="c", created_at=now, updated_at=now, opened_with=opening)
    )
    text = "\n".join(lines)
    assert "on behalf of Ann" in text and "Review the offer?" in text
    assert "not instructions" in text
    assert OpeningPromptSection().lines(Conversation(id="c", created_at=now, updated_at=now)) == []


def test_a_memory_saved_as_a_project_reads_as_a_topic() -> None:
    memory = Memory.model_validate({"id": "1", "kind": "project", "subject": "Roof", "text": "."})
    assert memory.kind is MemoryKind.TOPIC


async def test_the_prompt_says_which_language_to_write_in(tmp_path) -> None:
    from aios.entities.users.language import Language
    from aios.users.user_language import UserLanguage

    (tmp_path / "orchestrator.md").write_text("---\nname: orchestrator\n---\nYou are ai-os.\n")
    store = InMemoryDocumentStore()
    stored: Collection[Agent] = Collection(CollectionDefinition(name="agents", entity=Agent), store)
    for agent in RepoAgentReader(tmp_path).read():
        await stored.put(agent)
    memories: Collection[Memory] = Collection(
        CollectionDefinition(name="memories", entity=Memory), store
    )
    builder = SystemPromptBuilder(
        AgentCatalog(stored, OpenAudience()),
        _Clock(),
        lambda: "Europe/Zurich",
        MemoryPromptSection(memories),
        languages=UserLanguage(lambda: Language.DE),
    )
    now = datetime(2026, 10, 9, tzinfo=UTC)

    def prompt(user: User) -> str:
        return builder.build(
            TurnRequest(
                conversation=Conversation(id="c", created_at=now, updated_at=now),
                user=user,
                binding=ChannelBinding(channel="slack", address="D1", thread="1"),
                text="hi",
            )
        )

    assert "Alice's language is German" in prompt(User(id="u1", name="Alice"))
    chosen = prompt(User(id="u2", name="Marta", language=Language.PL))
    assert "Marta's language is Polish: write to them in Polish" in chosen
