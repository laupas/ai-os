import asyncio
from datetime import UTC, datetime

from aios.admission.admitting_agent_engine import AdmittingAgentEngine
from aios.admission.turn_admission import TurnAdmission
from aios.engine.agent_engine import AgentEngine
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.progress.progress_event import ProgressEvent
from tests.fakes.fake_clock import FakeClock

AT = datetime(2026, 12, 11, tzinfo=UTC)


class _HeldEngine(AgentEngine):
    def __init__(self) -> None:
        self.requests: list[TurnRequest] = []
        self.release = asyncio.Event()

    async def run_turn(self, request, on_progress, on_text=None):  # type: ignore[no-untyped-def]
        self.requests.append(request)
        await self.release.wait()
        return TurnResult(text="ok", session_id=None)


class _Agents:
    def __init__(self, remote: bool = False) -> None:
        self._agent = Agent.model_validate(
            {"id": "a", "description": "d", "prompt": "p"}
            | ({"runs_on": ["mac"]} if remote else {})
        )

    def main(self, name: str | None) -> Agent:
        return self._agent


def _request(conversation_id: str) -> TurnRequest:
    binding = ChannelBinding(channel="web", address="u", thread=conversation_id)
    return TurnRequest(
        conversation=Conversation(
            id=conversation_id, bindings=[binding], created_at=AT, updated_at=AT
        ),
        user=User(id="u", name="User"),
        binding=binding,
        text="hi",
    )


async def _settle() -> None:
    for _ in range(5):
        await asyncio.sleep(0)


async def test_a_waiting_turn_says_so_then_runs_with_its_slot() -> None:
    inner = _HeldEngine()
    engine = AdmittingAgentEngine(
        inner,
        TurnAdmission(lambda: 1, lambda: 10),
        _Agents(),  # type: ignore[arg-type]
        FakeClock(),
    )
    events: dict[str, list[str]] = {"one": [], "two": []}

    def note(name: str):  # type: ignore[no-untyped-def]
        async def on(event: ProgressEvent) -> None:
            events[name].append(event.label)

        return on

    first = asyncio.create_task(engine.run_turn(_request("one"), note("one")))
    await _settle()
    second = asyncio.create_task(engine.run_turn(_request("two"), note("two")))
    await _settle()
    assert events == {"one": [], "two": ["Waiting for a free slot"]}
    assert len(inner.requests) == 1 and inner.requests[0].slot is not None
    inner.release.set()
    await asyncio.gather(first, second)
    assert [r.conversation.id for r in inner.requests] == ["one", "two"]


async def test_a_turn_on_a_runner_takes_no_slot() -> None:
    inner = _HeldEngine()
    inner.release.set()
    admission = TurnAdmission(lambda: 1, lambda: 0)
    engine = AdmittingAgentEngine(
        inner,
        admission,
        _Agents(remote=True),  # type: ignore[arg-type]
        FakeClock(),
    )

    async def ignore(event: ProgressEvent) -> None:
        return None

    async with admission.admit(_turn()):
        result = await engine.run_turn(_request("remote"), ignore)
    assert result.text == "ok" and inner.requests[0].slot is None


def _turn():  # type: ignore[no-untyped-def]
    from aios.admission.admitted_turn import AdmittedTurn
    from aios.admission.turn_priority import TurnPriority

    return AdmittedTurn(
        conversation_id="busy",
        user_id="u",
        user_name="User",
        agent="a",
        priority=TurnPriority.INTERACTIVE,
        since=AT,
    )
