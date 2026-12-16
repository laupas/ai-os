import asyncio

from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.config.budget_limit import BudgetLimit
from aios.config.budgets_config import BudgetsConfig
from aios.conversations.inbound_message import InboundMessage
from aios.engine.turn_request import TurnRequest
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.progress.progress_event import ProgressEvent
from aios.users.user_language import UserLanguage
from tests.budgets.budget_bench import BudgetBench
from tests.fakes.fake_engine import FakeEngine
from tests.fakes.world import World

NOT_ALLOWED = Phrases.text(Phrase.NOT_ALLOWED, Language.EN)
STOPPED = Phrases.text(Phrase.STOPPED, Language.EN)

BINDING = ChannelBinding(channel="fake", address="room", thread="t1")


def _message(sender: str, text: str = "hi") -> InboundMessage:
    return InboundMessage(
        binding=BINDING, sender=ChannelAccount(channel="fake", address=sender), text=text
    )


async def test_unknown_sender_is_refused_and_nothing_runs() -> None:
    world = await World().setup()
    await world.gateway.handle(_message("stranger"))
    assert world.channel.texts() == [NOT_ALLOWED]
    assert world.engine.requests == []  # type: ignore[attr-defined]


async def test_user_without_chat_permission_is_refused() -> None:
    world = await World().setup()
    await world.gateway.handle(_message("bob"))
    assert world.channel.texts() == [NOT_ALLOWED]


async def test_turn_replies_records_history_and_keeps_the_session() -> None:
    world = await World(engine=FakeEngine(reply="hello", session_id="s-42")).setup()
    await world.gateway.handle(_message("alice", "hi"))

    assert world.channel.texts() == ["hello"]
    conversation = world.resolver.find(BINDING)
    assert conversation is not None and conversation.agent_session_id == "s-42"
    history = await world.recorder.history(conversation.id)
    assert [(m.role, m.text) for m in history] == [
        (MessageRole.USER, "hi"),
        (MessageRole.ASSISTANT, "hello"),
    ]


async def test_the_steps_of_a_turn_are_recorded_before_the_reply() -> None:
    steps = [
        ProgressEvent(label="Asking the second-brain agent", tool_name="Task"),
        ProgressEvent(label="Asking the second-brain agent", tool_name="Task"),
        ProgressEvent(label="Looking through notes", tool_name="Grep"),
    ]
    world = await World(engine=FakeEngine(reply="hello", progress=steps)).setup()
    await world.gateway.handle(_message("alice", "hi"))

    conversation = world.resolver.find(BINDING)
    assert conversation is not None
    history = await world.recorder.history(conversation.id)
    assert [(m.role, m.text) for m in history] == [
        (MessageRole.USER, "hi"),
        (MessageRole.ACTIVITY, "Asking the second-brain agent\nLooking through notes"),
        (MessageRole.ASSISTANT, "hello"),
    ]


async def test_next_turn_resumes_the_stored_session() -> None:
    engine = FakeEngine(session_id="s-1")
    world = await World(engine=engine).setup()
    await world.gateway.handle(_message("alice"))
    await world.gateway.handle(_message("alice"))
    assert [r.conversation.agent_session_id for r in engine.requests] == [None, "s-1"]


async def test_engine_failure_is_reported_not_raised() -> None:
    async def fail(_: TurnRequest) -> None:
        raise RuntimeError("no network")

    world = await World(engine=FakeEngine(behaviour=fail)).setup()
    await world.gateway.handle(_message("alice"))
    assert world.channel.texts() == ["Something went wrong: no network"]


async def test_a_typed_yes_answers_a_waiting_approval_instead_of_starting_a_turn() -> None:
    answers: list[str | None] = []

    async def ask(request: TurnRequest) -> None:
        answers.append(
            await world.approval_service.request(
                request.conversation.id, request.binding, "Go?", ["Yes", "No"]
            )
        )

    engine = FakeEngine(behaviour=ask)
    world = await World(engine=engine).setup()
    turn = asyncio.create_task(world.gateway.handle(_message("alice", "do it")))
    await asyncio.sleep(0.01)
    await world.gateway.handle(_message("alice", "yes"))
    await turn
    assert answers == ["Yes"] and len(engine.requests) == 1


async def test_a_spoken_yes_never_answers_a_waiting_approval() -> None:
    answers: list[str | None] = []

    async def ask(request: TurnRequest) -> None:
        if len(engine.requests) == 1:
            answers.append(
                await world.approval_service.request(
                    request.conversation.id, request.binding, "Go?", ["Yes", "No"]
                )
            )

    engine = FakeEngine(behaviour=ask)
    world = await World(engine=engine).setup()
    turn = asyncio.create_task(world.gateway.handle(_message("alice", "do it")))
    await asyncio.sleep(0.01)
    spoken = asyncio.create_task(
        world.gateway.handle(_message("alice", "yes").model_copy(update={"voice": True}))
    )
    await asyncio.sleep(0.01)
    assert answers == [] and not spoken.done()  # still waiting, queued behind the turn

    await world.gateway.handle(_message("alice", "no"))
    await turn
    await spoken
    assert answers == ["No"]
    assert [r.voice for r in engine.requests] == [False, True]


async def test_stop_cancels_the_running_turn() -> None:
    async def hang(_: TurnRequest) -> None:
        await asyncio.sleep(60)

    world = await World(engine=FakeEngine(behaviour=hang)).setup()
    turn = asyncio.create_task(world.gateway.handle(_message("alice")))
    await asyncio.sleep(0.01)
    assert await world.gateway.cancel(BINDING, ChannelAccount(channel="fake", address="alice"))
    await turn
    assert world.channel.texts() == [STOPPED]


async def test_two_first_messages_at_once_make_one_conversation() -> None:
    world = await World(engine=FakeEngine(reply="ok")).setup()
    await asyncio.gather(
        world.gateway.handle(_message("alice", "one")),
        world.gateway.handle(_message("alice", "two")),
    )
    assert len(world.conversations.all()) == 1
    assert world.channel.texts() == ["ok", "ok"]


async def test_a_change_made_during_a_turn_survives_its_end() -> None:
    world_box: list[World] = []

    async def share_meanwhile(request: TurnRequest) -> None:
        await world_box[0].resolver.update(request.conversation.id, team_ids=["sales"])

    world = await World(engine=FakeEngine(reply="ok", behaviour=share_meanwhile)).setup()
    world_box.append(world)
    await world.gateway.handle(_message("alice", "hi"))
    conversation = world.resolver.find(BINDING)
    assert conversation is not None
    assert conversation.team_ids == ["sales"] and conversation.agent_session_id == "session-1"


async def test_a_message_that_may_not_answer_approvals_never_does() -> None:
    answers: list[str | None] = []

    async def ask(request: TurnRequest) -> None:
        if len(engine.requests) == 1:
            answers.append(
                await world.approval_service.request(
                    request.conversation.id, request.binding, "Go?", ["Yes", "No"]
                )
            )

    engine = FakeEngine(behaviour=ask)
    world = await World(engine=engine).setup()
    turn = asyncio.create_task(world.gateway.handle(_message("alice", "do it")))
    await asyncio.sleep(0.01)
    mailed = asyncio.create_task(
        world.gateway.handle(
            _message("alice", "yes").model_copy(update={"answers_approvals": False})
        )
    )
    await asyncio.sleep(0.01)
    assert answers == [] and not mailed.done()  # a message of its own, waiting its turn
    await world.gateway.handle(_message("alice", "no"))
    await turn
    await mailed
    assert answers == ["No"]
    assert [r.text for r in engine.requests] == ["do it", "yes"]


async def test_a_new_conversation_may_be_given_its_agent_by_the_message() -> None:
    world = await World().setup()
    await world.gateway.handle(_message("alice").model_copy(update={"agent": "triage"}))
    await world.gateway.handle(_message("alice", "again").model_copy(update={"agent": "other"}))
    assert [r.conversation.agent for r in world.engine.requests] == ["triage", "triage"]


async def test_a_refused_turn_says_why_in_the_channel_as_it_was_written() -> None:
    world = await World().setup()
    bench = await BudgetBench(BudgetsConfig(users={"alice": BudgetLimit(month=0)})).setup()
    world.gateway._engine = BudgetingAgentEngine(  # noqa: SLF001
        world.engine, bench.gate, bench.messages, UserLanguage(lambda: Language.EN)
    )
    await world.gateway.handle(_message("alice"))
    [text] = world.channel.texts()
    assert text.startswith("Not started: the budget user alice, month is used up")
    assert "Something went wrong" not in text
    assert world.engine.requests == []  # type: ignore[attr-defined]
