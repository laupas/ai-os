from datetime import UTC, datetime

from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.users.user import User
from aios.storage.collection_definition import CollectionDefinition

MEMORIES = CollectionDefinition(
    name="memories", entity=Memory, owner_field="user_id", team_field="team_id"
)
CONVERSATIONS = CollectionDefinition(
    name="conversations", entity=Conversation, owner_field="participants", team_field="team_ids"
)
ANNA = User(id="anna", name="Anna", team_ids=["sales"])
BEN = User(id="ben", name="Ben")
NOW = datetime(2026, 12, 8, tzinfo=UTC)


def test_a_teams_memory_is_its_members_only() -> None:
    memory = Memory(id="m", text="x", team_id="sales")
    assert MEMORIES.visible_to(memory, ANNA)
    assert not MEMORIES.visible_to(memory, BEN)
    assert MEMORIES.is_shared(memory)


def test_own_and_everyones_memories_are_unchanged() -> None:
    assert MEMORIES.visible_to(Memory(id="m", text="x"), BEN)
    assert MEMORIES.visible_to(Memory(id="m", text="x", user_id="ben"), BEN)
    assert not MEMORIES.visible_to(Memory(id="m", text="x", user_id="anna"), BEN)


def test_a_conversation_shared_with_a_team_is_visible_to_its_members() -> None:
    conversation = Conversation(
        id="c", participants=["ben"], team_ids=["sales"], created_at=NOW, updated_at=NOW
    )
    assert CONVERSATIONS.visible_to(conversation, ANNA)
    assert conversation.readable_by(ANNA)
    assert not conversation.model_copy(update={"team_ids": []}).readable_by(ANNA)
