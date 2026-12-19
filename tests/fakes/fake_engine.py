from collections.abc import Awaitable, Callable

from claude_agent_sdk import HookContext

from aios.agents.agent_tracker import AgentTracker
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.text_delta import TextDelta
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.progress.progress_event import ProgressEvent
from aios.steering.steering_hook import SteeringHook
from aios.steering.steering_inbox import SteeringInbox
from aios.steering.steering_note import SteeringNote


class FakeEngine(AgentEngine):
    """Answers with a fixed reply, or runs a scripted behaviour.

    `tool_calls` stand for the turn's tool calls, run after `behaviour`. With
    `steering`, a steerable turn runs the real `SteeringHook` after each, as the
    CLI's `PostToolUse` would, and `seen` records what it handed the agent.
    """

    def __init__(
        self,
        reply: str = "ok",
        session_id: str = "session-1",
        behaviour: Callable[[TurnRequest], Awaitable[None]] | None = None,
        deltas: list[TextDelta] | None = None,
        progress: list[ProgressEvent] | None = None,
        tool_calls: list[Callable[[TurnRequest], Awaitable[None]]] | None = None,
        steering: SteeringInbox | None = None,
    ) -> None:
        self._reply = reply
        self._session_id = session_id
        self._behaviour = behaviour
        self._deltas = deltas or []
        self._progress = progress or []
        self._tool_calls = tool_calls or []
        self.steering = steering
        self.requests: list[TurnRequest] = []
        self.seen: list[list[str]] = []
        """Per turn, what steering handed the agent after each tool call."""

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        self.requests.append(request)
        seen: list[str] = []
        self.seen.append(seen)
        if self._behaviour is not None:
            await self._behaviour(request)
        hook = (
            SteeringHook(
                self.steering,
                SteeringNote(),
                request.conversation.id,
                request.user.id,
                AgentTracker(),
                on_progress,
            )
            if self.steering is not None and request.steerable
            else None
        )
        for call in self._tool_calls:
            await call(request)
            if hook is not None:
                after = hook.hooks()["PostToolUse"][0].hooks[0]
                out = await after(
                    {"hook_event_name": "PostToolUse", "tool_name": "fake"},
                    None,
                    HookContext(signal=None),
                )
                if out:
                    seen.append(out["hookSpecificOutput"]["additionalContext"])
        for event in self._progress:
            await on_progress(event)
        for delta in self._deltas:
            if on_text is not None:
                await on_text(delta)
        return TurnResult(text=self._reply, session_id=self._session_id)
