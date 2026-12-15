from aios.conversations.artifact_store import ArtifactStore
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.conversation import Conversation
from aios.workflows.step_documents import StepDocuments
from tests.fakes.world import World


async def test_only_pdfs_of_conversations_the_user_may_read_are_handed_on() -> None:
    world = await World().setup()
    store = ArtifactStore(world.store)
    now = world.clock.now()
    for conversation, people in (("mine", ["alice"]), ("theirs", ["bob"])):
        await world.conversations.put(
            Conversation(id=conversation, participants=people, created_at=now, updated_at=now)
        )
    for artifact_id, conversation, format in (
        ("a" * 16, "mine", ArtifactFormat.PDF),
        ("b" * 16, "theirs", ArtifactFormat.PDF),
        ("c" * 16, "mine", ArtifactFormat.MARKDOWN),
    ):
        await store.put(
            Artifact(
                id=artifact_id,
                conversation_id=conversation,
                user_id="x",
                title=artifact_id[:1],
                format=format,
                content="x",
                created_at=now,
            )
        )
    text = " ".join(f"aios:artifact/{c * 16}" for c in "abcd") + " aios:artifact/" + "a" * 16
    found = await StepDocuments(store, world.conversations).resolve(text, world.alice)
    assert [a.id for a in found] == ["a" * 16]
