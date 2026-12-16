from datetime import timedelta

from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.consolidation.consolidation_mark import MARK
from aios.entities.memories.memory_kind import MemoryKind
from tests.consolidation.harness import Harness


async def _collect(h: Harness, user_id: str = "alice", **config: object):  # type: ignore[no-untyped-def]
    since = h.world.clock.now() - timedelta(days=1)
    return await h.input.collect(
        h.user(user_id),
        since,
        MemoryConsolidationConfig(**config),  # type: ignore[arg-type]
    )


async def test_a_pass_reads_only_what_the_user_s_turns_may_see(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("mine", "alice", "I moved to Basel", "Noted.")
    await h.chat("team", "bob", "Sales meets on Mondays", "Ok.", team_ids=["sales"])
    await h.chat("bobs", "bob", "my doctor is Dr. Keller", "Ok.")
    await h.chat("quiet", "alice", "hidden run text", hidden=True)
    await h.chat("visitor", "alice", "a visitor wrote this", visitor="v1")
    await h.chat("own-pass", "alice", "an earlier pass's prompt")
    pass_conversation = h.world.conversations.get("own-pass")
    assert pass_conversation is not None
    await h.world.conversations.put(pass_conversation.model_copy(update={"trigger_id": MARK}))
    await h.memory("m-alice", "Likes tea")
    await h.memory("m-bob", "Hates tea", user_id="bob")
    await h.memory("m-team", "Sales uses Pipedrive", user_id=None, team_id="sales")
    await h.memory("m-other-team", "Ops on call", user_id=None, team_id="ops")
    await h.memory("m-all", "Office closes at 18:00", user_id=None)

    material = await _collect(h)

    text = material.conversations_text
    assert "I moved to Basel" in text and "Sales meets on Mondays" in text
    for unseen in ("Dr. Keller", "hidden run text", "a visitor wrote", "earlier pass"):
        assert unseen not in text
    assert set(material.memories) == {"m-alice", "m-team", "m-all"}
    assert "Hates tea" not in material.memories_text and "Ops on call" not in material.memories_text
    assert (material.conversations, material.messages) == (2, 4)


async def test_nothing_new_means_nothing_to_read(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat("old", "alice", "long ago")
    h.world.clock.advance(timedelta(days=3))

    material = await _collect(h)

    assert material.read_until is None and material.messages == 0


async def test_the_input_is_capped_oldest_first_and_the_rest_waits(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    lines = [f"message number {i} " + "x" * 300 for i in range(20)]
    await h.chat("long", "alice", *lines)

    material = await _collect(h, max_input_chars=2000, max_message_chars=200)

    assert material.truncated
    assert "message number 0" in material.conversations_text
    assert "message number 19" not in material.conversations_text
    assert material.chars <= 2000
    assert "[cut off]" in material.conversations_text
    history = await h.world.recorder.history("long")
    read = history[material.messages - 1]
    assert material.read_until == read.created_at


async def test_credentials_are_redacted_before_the_model_sees_them(tmp_path) -> None:  # type: ignore[no-untyped-def]
    h = await Harness(tmp_path).setup()
    await h.chat(
        "keys",
        "alice",
        "my bank password is Gr4nd!Canyon and the key sk-ant-api03-AbCdEfGhIjKlMnOpQrStUv",
        "I will not keep that.",
    )
    await h.memory("m1", "Card 4111 1111 1111 1111 for travel", kind=MemoryKind.NOTE)
    h.engine.plan(add=[], merge=[], remove=[])

    await h.run()

    prompt = h.prompt()
    assert "Gr4nd!Canyon" not in prompt and "sk-ant-api03" not in prompt
    assert "4111 1111" not in prompt
    assert "[redacted]" in prompt
