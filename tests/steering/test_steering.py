"""Messages sent while a turn runs: the turn takes them between tool calls, or they
start the next turn, each exactly once."""

import asyncio

from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.conversations.conversation_event import ConversationEvent
from aios.conversations.conversation_observer import ConversationObserver
from aios.conversations.inbound_image import InboundImage
from aios.conversations.inbound_message import InboundMessage
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.users.default_groups import DefaultGroups
from tests.fakes.fake_engine import FakeEngine
from tests.fakes.world import World

BINDING = ChannelBinding(channel="fake", address="room", thread="t1")
AFTER_QUESTION = Phrases.text(Phrase.STEER_AFTER_QUESTION, Language.EN)


def _message(sender: str, text: str, **fields: object) -> InboundMessage:
    return InboundMessage(
        binding=BINDING,
        sender=ChannelAccount(channel="fake", address=sender),
        text=text,
        **fields,  # type: ignore[arg-type]
    )


class _Gate:
    """A tool call that runs until the test lets it end."""

    def __init__(self) -> None:
        self.started = asyncio.Event()
        self.release = asyncio.Event()

    async def __call__(self, _: TurnRequest) -> None:
        self.started.set()
        await self.release.wait()


class _Progress(ConversationObserver):
    def __init__(self) -> None:
        self.labels: list[str] = []

    def notify(self, event: ConversationEvent) -> None:
        if event.kind == "progress" and event.text:
            self.labels.append(event.text)


class _EndsSlowly(AgentEngine):
    """Its last tool call is over; the turn has not ended yet."""

    def __init__(self, inner: FakeEngine) -> None:
        self.inner = inner
        self.ending = asyncio.Event()
        self.end = asyncio.Event()

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        result = await self.inner.run_turn(request, on_progress, on_text)
        if len(self.inner.requests) == 1:
            self.ending.set()
            await self.end.wait()
        return result


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0.01)


async def _history(world: World) -> list[tuple[MessageRole, str]]:
    conversation = world.resolver.find(BINDING)
    assert conversation is not None
    return [(m.role, m.text) for m in await world.recorder.history(conversation.id)]


async def test_a_message_during_a_turn_goes_into_it_and_starts_no_turn() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="done", tool_calls=[gate, gate])
    progress = _Progress()
    world = await World(engine=engine, observers=[progress]).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "my meetings")))
    await gate.started.wait()
    steer = asyncio.create_task(world.gateway.handle(_message("alice", "use the work calendar")))
    await _settle()
    gate.release.set()
    await turn
    await steer

    assert len(engine.requests) == 1
    assert len(engine.seen[0]) == 1
    assert "use the work calendar" in engine.seen[0][0]
    assert 'from="Alice"' in engine.seen[0][0]
    assert "Got it: use the work calendar" in progress.labels
    assert world.channel.texts() == ["done"]  # answered once, in the turn
    history = await _history(world)
    assert history.count((MessageRole.USER, "use the work calendar")) == 1
    assert history[-1] == (MessageRole.ASSISTANT, "done")


async def test_a_message_right_as_the_turn_ends_is_the_next_turn_once() -> None:
    inner = FakeEngine(reply="ok", tool_calls=[lambda _: asyncio.sleep(0)])
    engine = _EndsSlowly(inner)
    world = await World(engine=engine).setup()
    inner.steering = world.steering

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "first")))
    await engine.ending.wait()
    late = asyncio.create_task(world.gateway.handle(_message("alice", "only last week")))
    await _settle()
    engine.end.set()
    await turn
    await late

    assert [r.text for r in inner.requests] == ["first", "only last week"]
    assert inner.seen == [[], []]  # nobody took it during the first turn
    assert world.channel.texts() == ["ok", "ok"]


async def test_two_quick_messages_go_into_the_turn_in_order() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="done", tool_calls=[gate])
    progress = _Progress()
    world = await World(engine=engine, observers=[progress]).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "draft a mail")))
    await gate.started.wait()
    one = asyncio.create_task(world.gateway.handle(_message("alice", "in German")))
    await _settle()
    two = asyncio.create_task(world.gateway.handle(_message("alice", "stop after the draft")))
    await _settle()
    gate.release.set()
    await asyncio.gather(turn, one, two)

    assert len(engine.requests) == 1
    [handed] = engine.seen[0]
    assert handed.index("in German") < handed.index("stop after the draft")
    assert progress.labels.count("Got it: in German") == 1
    assert progress.labels.count("Got it: stop after the draft") == 1
    assert world.channel.texts() == ["done"]


async def test_two_quick_messages_a_turn_could_not_take_run_as_turns_in_order() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", behaviour=gate)  # no tool call ends: nothing taken
    world = await World(engine=engine).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "first")))
    await gate.started.wait()
    one = asyncio.create_task(world.gateway.handle(_message("alice", "second")))
    await _settle()
    two = asyncio.create_task(world.gateway.handle(_message("alice", "third")))
    await _settle()
    gate.release.set()
    await asyncio.gather(turn, one, two)

    assert [r.text for r in engine.requests] == ["first", "second", "third"]
    assert world.channel.texts() == ["ok", "ok", "ok"]


async def test_the_next_turn_may_take_a_message_left_by_the_one_before() -> None:
    inner = FakeEngine(reply="ok", tool_calls=[lambda _: asyncio.sleep(0)])
    engine = _EndsSlowly(inner)
    world = await World(engine=engine).setup()
    inner.steering = world.steering

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "first")))
    await engine.ending.wait()  # past its last tool call: it takes nothing more
    second = asyncio.create_task(world.gateway.handle(_message("alice", "second")))
    await _settle()
    third = asyncio.create_task(world.gateway.handle(_message("alice", "third")))
    await _settle()
    engine.end.set()
    await asyncio.gather(turn, second, third)

    # "second" became a turn, whose tool call took "third": nothing ran twice.
    assert [r.text for r in inner.requests] == ["first", "second"]
    assert inner.seen[0] == [] and "third" in inner.seen[1][0]
    assert world.channel.texts() == ["ok", "ok"]


async def test_someone_else_in_a_shared_conversation_does_not_steer() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", tool_calls=[gate])
    world = await World(engine=engine).setup()
    await world.users.put(world.bob.model_copy(update={"group_ids": [DefaultGroups.MEMBER]}))

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "plan the offsite")))
    await gate.started.wait()
    other = asyncio.create_task(world.gateway.handle(_message("bob", "use my calendar")))
    await _settle()
    gate.release.set()
    await turn
    gate.release.set()
    await other

    assert engine.seen[0] == []  # Alice's turn never saw Bob's message
    assert [(r.user.id, r.text) for r in engine.requests] == [
        ("alice", "plan the offsite"),
        ("bob", "use my calendar"),
    ]
    assert world.channel.texts() == ["ok", "ok"]


async def test_a_trigger_turn_takes_no_message() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", tool_calls=[gate])
    world = await World(engine=engine).setup()

    run = asyncio.create_task(
        world.gateway.start_turn(world.alice, [BINDING], "daily check", trigger_id="day")
    )
    await gate.started.wait()
    message = asyncio.create_task(world.gateway.handle(_message("alice", "skip the weather")))
    await _settle()
    gate.release.set()
    await run
    await message

    assert not engine.requests[0].steerable
    assert engine.seen[0] == []
    assert [r.text for r in engine.requests] == ["daily check", "skip the weather"]


async def test_a_workflow_step_takes_no_message() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", tool_calls=[gate])
    world = await World(engine=engine).setup()

    step = asyncio.create_task(world.gateway.ask(world.alice, BINDING, "summarise", agent=None))
    await gate.started.wait()
    message = asyncio.create_task(world.gateway.handle(_message("alice", "shorter please")))
    await _settle()
    gate.release.set()
    await step
    await message

    assert not engine.requests[0].steerable
    assert [r.text for r in engine.requests] == ["summarise", "shorter please"]


async def test_text_while_a_question_waits_is_no_answer_and_follows_it() -> None:
    answers: list[str | None] = []

    async def ask(request: TurnRequest) -> None:
        answers.append(
            await world.approval_service.request(
                request.conversation.id, request.binding, "Send it?", ["Yes", "No"]
            )
        )

    engine = FakeEngine(reply="sent", tool_calls=[ask])
    progress = _Progress()
    world = await World(engine=engine, observers=[progress]).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "mail Bob")))
    await _settle()
    steer = asyncio.create_task(world.gateway.handle(_message("alice", "cc Carol too")))
    await _settle()
    assert answers == []  # no answer to the question
    assert AFTER_QUESTION in progress.labels

    await world.gateway.handle(_message("alice", "yes"))  # an option still answers
    await turn
    await steer

    assert answers == ["Yes"]
    assert len(engine.requests) == 1
    assert "cc Carol too" in engine.seen[0][0]


async def test_mail_never_steers() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", tool_calls=[gate])
    world = await World(engine=engine).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "first")))
    await gate.started.wait()
    mail = asyncio.create_task(
        world.gateway.handle(
            _message("alice", "a reply by mail", steers=False, answers_approvals=False)
        )
    )
    await _settle()
    gate.release.set()
    await turn
    gate.release.set()
    await mail

    assert engine.seen[0] == []
    assert [r.text for r in engine.requests] == ["first", "a reply by mail"]


async def test_a_message_with_a_picture_waits_for_the_next_turn() -> None:
    gate = _Gate()
    engine = FakeEngine(reply="ok", tool_calls=[gate])
    world = await World(engine=engine).setup()

    turn = asyncio.create_task(world.gateway.handle(_message("alice", "first")))
    await gate.started.wait()
    picture = asyncio.create_task(
        world.gateway.handle(
            _message("alice", "and this one", images=[InboundImage(data=b"not a picture")])
        )
    )
    await _settle()
    gate.release.set()
    await turn
    await picture

    assert engine.seen[0] == []
    assert len(engine.requests) == 2 and engine.requests[1].text.startswith("and this one")
