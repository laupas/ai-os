import asyncio
import logging
from collections.abc import AsyncIterator, Callable
from typing import Any

from claude_agent_sdk import ClaudeSDKClient, ResultMessage, SystemMessage

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.engine.agent_engine import AgentEngine, ProgressCallback, TextCallback
from aios.engine.claude_options_factory import ClaudeOptionsFactory
from aios.engine.host_placement import HostPlacement
from aios.engine.host_run import HostRun
from aios.engine.progress_stream_mapper import ProgressStreamMapper
from aios.engine.text_stream_mapper import TextStreamMapper
from aios.engine.turn_deadline import TurnDeadline
from aios.engine.turn_failed_error import TurnFailedError
from aios.engine.turn_request import TurnRequest
from aios.engine.turn_result import TurnResult
from aios.engine.usage_meter import UsageMeter
from aios.progress.progress_event import ProgressEvent

log = logging.getLogger(__name__)


class ClaudeAgentEngine(AgentEngine):
    """Runs a turn with a fresh SDK client that resumes the conversation's session.

    A client per turn is slower to start than a warm one, but context can never
    be lost: it lives in the stored session id, not in a running process.

    With `placement`, an agent that runs on a runner has its CLI started there;
    the SDK client stays here, so the permission gate, the hooks and ai-os's own
    tools work as for any other turn.
    """

    def __init__(
        self,
        options_factory: ClaudeOptionsFactory,
        mapper: ProgressStreamMapper,
        text_mapper: TextStreamMapper,
        timeout_seconds: Callable[[], float],
        board: ConnectorStatusBoard | None = None,
        placement: HostPlacement | None = None,
    ) -> None:
        self._placement = placement
        self._options = options_factory
        self._mapper = mapper
        self._text_mapper = text_mapper
        self._timeout = timeout_seconds
        self._board = board

    async def run_turn(
        self,
        request: TurnRequest,
        on_progress: ProgressCallback,
        on_text: TextCallback | None = None,
    ) -> TurnResult:
        resume = request.conversation.agent_session_id
        acted = False

        async def tracking_progress(event):  # type: ignore[no-untyped-def]
            nonlocal acted
            acted = acted or not event.is_waiting
            await on_progress(event)

        try:
            return await self._attempt(request, resume, tracking_progress, on_text)
        except (TimeoutError, asyncio.CancelledError, AgentUnavailableError):
            raise
        except Exception as exc:
            # A session that cannot be resumed (e.g. its transcript is gone) fails at
            # once. Retrying without it is only safe when nothing was done yet.
            if resume is None or acted:
                raise
            log.warning("could not resume session %s (%s); starting a new one", resume, exc)
            return await self._attempt(request, None, on_progress, on_text)

    async def _attempt(
        self,
        request: TurnRequest,
        resume: str | None,
        on_progress: ProgressCallback,
        on_text: TextCallback | None,
    ) -> TurnResult:
        """Places the turn first: waiting for a runner is not part of its time."""
        if self._placement is None:
            return await self._run(request, resume, None, on_progress, on_text)

        async def waiting(why: str) -> None:
            await on_progress(ProgressEvent.waiting("Waiting for a free runner"))

        async with self._placement.placed(request, waiting) as host:
            return await self._run(request, resume, host, on_progress, on_text)

    async def _run(
        self,
        request: TurnRequest,
        resume: str | None,
        host: HostRun | None,
        on_progress: ProgressCallback,
        on_text: TextCallback | None,
    ) -> TurnResult:
        timeout = self._timeout()
        deadline = TurnDeadline(timeout)
        options = self._options.create(request, resume, deadline, host, on_progress)
        transport = host.transport(options) if host else None
        result: ResultMessage | None = None
        meter = UsageMeter(request.conversation.agent or AgentCatalog.ORCHESTRATOR)
        try:
            async with (
                deadline.running(),
                ClaudeSDKClient(options=options, transport=transport) as client,
            ):
                await client.query(self._prompt(request))
                async for message in client.receive_response():
                    if (
                        self._board
                        and isinstance(message, SystemMessage)
                        and message.subtype == "init"
                    ):
                        self._board.record(message.data)
                    for event in self._mapper.events(message):
                        await on_progress(event)
                    if on_text is not None and (delta := self._text_mapper.delta(message)):
                        await on_text(delta)
                    meter.observe(message)
                    if isinstance(message, ResultMessage):
                        result = message
        except TimeoutError as exc:
            minutes = round(timeout / 60)
            raise TimeoutError(
                f"the agent worked for more than {minutes} minutes and was stopped"
            ) from exc
        if result is None:
            raise RuntimeError("the agent ended without a result")
        metrics = meter.metrics(result)
        if result.is_error:
            raise TurnFailedError(result.result or result.subtype, metrics)
        return TurnResult(text=result.result or "", session_id=result.session_id, metrics=metrics)

    @staticmethod
    def _prompt(request: TurnRequest) -> str | AsyncIterator[dict[str, Any]]:
        """The user's message: plain text, or with images one message of content
        blocks, the images first as the API recommends."""
        if not request.images:
            return request.text
        content: list[dict[str, Any]] = [
            {
                "type": "image",
                "source": {"type": "base64", "media_type": i.mime_type, "data": i.data},
            }
            for i in request.images
        ]
        if request.text.strip():
            content.append({"type": "text", "text": request.text})

        async def messages() -> AsyncIterator[dict[str, Any]]:
            yield {
                "type": "user",
                "message": {"role": "user", "content": content},
                "parent_tool_use_id": None,
            }

        return messages()
