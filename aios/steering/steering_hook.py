from typing import Any

from claude_agent_sdk import HookContext, HookMatcher

from aios.agents.agent_tracker import AgentTracker
from aios.engine.agent_engine import ProgressCallback
from aios.progress.progress_event import ProgressEvent
from aios.steering.steering_inbox import SteeringInbox
from aios.steering.steering_note import SteeringNote


class SteeringHook:
    """Hands the messages its user sent during one turn to the agent, each time a
    tool call ends (`PostToolUse`, `PostToolUseFailure`): the first point where an
    agent takes input again, without stopping what runs.

    They go to whichever agent's call ended, so a subagent at work gets them itself;
    the main agent is told when the work comes back to it (`SteeringInbox.handed_on`).
    `delegate` names the agent of a turn that is itself handed work
    (`run_remote_agent`): what it takes is told to the turn that handed it on.
    """

    def __init__(
        self,
        inbox: SteeringInbox,
        note: SteeringNote,
        conversation_id: str,
        user_id: str,
        tracker: AgentTracker,
        progress: ProgressCallback | None = None,
        delegate: str | None = None,
    ) -> None:
        self._inbox = inbox
        self._note = note
        self._conversation_id = conversation_id
        self._user_id = user_id
        self._tracker = tracker
        self._progress = progress
        self._delegate = delegate

    def hooks(self) -> dict[str, list[HookMatcher]]:
        return {
            "PostToolUse": [HookMatcher(hooks=[self._after])],
            "PostToolUseFailure": [HookMatcher(hooks=[self._after])],
        }

    async def _after(
        self, data: Any, _tool_use_id: str | None, _context: HookContext
    ) -> dict[str, Any]:
        agent_id = data.get("agent_id")
        parts: list[str] = []
        if agent_id is None and self._delegate is None:
            handed = self._inbox.handed_on(self._conversation_id)
            if handed:
                parts.append(self._note.for_main(handed))
        taker = self._taker(agent_id)
        steers = self._inbox.take(self._conversation_id, self._user_id, by=taker)
        if steers:
            parts.append(self._note.for_agent(steers))
        for steer in steers:
            if self._progress is not None:
                await self._progress(ProgressEvent.steered(steer.notice))
        if not parts:
            return {}
        return {
            "hookSpecificOutput": {
                "hookEventName": data.get("hook_event_name", "PostToolUse"),
                "additionalContext": "\n\n".join(parts),
            }
        }

    def _taker(self, agent_id: str | None) -> str | None:
        """Who takes the messages when it is not the main agent of the turn."""
        if self._delegate is not None:
            return self._delegate
        if agent_id is None:
            return None
        return self._tracker.name_of(agent_id) or "a subagent"
