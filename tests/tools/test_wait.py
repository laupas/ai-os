import asyncio

import pytest

from aios.engine.turn_deadline import TurnDeadline
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.progress.progress_labeler import ProgressLabeler
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.tools.wait_tool import WaitTool
from tests.fakes.world import World


async def _context(deadline: TurnDeadline | None = None) -> ToolContext:
    world = await World().setup()
    binding = ChannelBinding(channel="fake", address="alice", thread="t")
    return ToolContext(conversation_id="c1", user=world.alice, binding=binding, deadline=deadline)


async def test_waits_the_seconds_asked_then_says_to_continue() -> None:
    slept: list[float] = []

    async def sleep(seconds: float) -> None:
        slept.append(seconds)

    answer = await WaitTool(sleep).run({"seconds": 90, "reason": "deploy"}, await _context())
    assert slept == [90.0]
    assert answer == "Waited 90 seconds; continue."


@pytest.mark.parametrize("seconds", [0, 601, "soon", None])
async def test_refuses_a_wait_out_of_range(seconds: object) -> None:
    with pytest.raises(ToolError):
        await WaitTool().run({"seconds": seconds}, await _context())


async def test_the_wait_does_not_count_against_the_turns_time() -> None:
    deadline = TurnDeadline(0.05)
    context = await _context(deadline)
    async with deadline.running():
        await WaitTool(lambda s: asyncio.sleep(0.1)).run({"seconds": 1}, context)


def test_progress_shows_the_wait_and_its_reason() -> None:
    label = ProgressLabeler().label("mcp__aios__wait", {"seconds": 120, "reason": "the build"})
    assert label == "Waiting 120 s: the build"
