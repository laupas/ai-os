import asyncio
import contextlib

from aiohttp import web

from aios.channels.web.web_event_hub import WebEventHub
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection

KEEPALIVE_SECONDS = 15
PREVIEW_CHARS = 120


class ConversationChat:
    """What a browser reads of a conversation, for the console's chat and an
    embedded one alike: a row of a list, the whole history with the approvals
    waiting in it, and the live events. Who may read which conversation is the
    routes' to decide."""

    def __init__(
        self,
        users: Collection[User],
        recorder: MessageRecorder,
        hub: WebEventHub,
        approvals: Collection[Approval],
    ) -> None:
        self._users = users
        self._recorder = recorder
        self._hub = hub
        self._approvals = approvals

    def summary(self, conversation: Conversation, writable: bool) -> dict[str, object]:
        names = [
            u.name for uid in conversation.participants if (u := self._users.get(uid)) is not None
        ]
        return {
            "id": conversation.id,
            "title": conversation.title,
            "channels": sorted({b.channel for b in conversation.bindings}),
            "participants": names,
            "team_ids": conversation.team_ids,
            "status": conversation.status,
            "agent": conversation.agent,
            "updated_at": conversation.updated_at.isoformat(),
            "writable": writable,
        }

    async def rows(self, conversations: list[Conversation], writable: bool) -> list[dict]:
        """A list's rows, the last written to first."""
        rows = []
        for conversation in conversations:
            history = await self._recorder.history(conversation.id)
            first = next((m.text for m in history if m.role == "user"), "")
            rows.append(
                {
                    **self.summary(conversation, writable),
                    "preview": first[:PREVIEW_CHARS],
                    "messages": len(history),
                    "last_at": history[-1].created_at.isoformat() if history else None,
                }
            )
        rows.sort(key=lambda r: r["last_at"] or r["updated_at"], reverse=True)
        return rows

    async def read(self, conversation: Conversation, writable: bool) -> dict[str, object]:
        history = await self._recorder.history(conversation.id)
        names = {u.id: u.name for u in self._users.all()}
        return {
            **self.summary(conversation, writable),
            "messages": [
                {
                    "id": m.id,
                    "role": m.role,
                    "author": names.get(m.author_user_id or "", None),
                    "channel": m.channel,
                    "text": m.text,
                    "created_at": m.created_at.isoformat(),
                    "artifact": m.artifact.model_dump(mode="json") if m.artifact else None,
                }
                for m in history
            ],
            # A tab opened while the turn waits for an answer must still show it.
            "approvals": [
                {
                    "id": a.id,
                    "question": a.question,
                    "options": a.options,
                    "voice_answerable": a.voice_answerable,
                }
                for a in sorted(self.pending(conversation.id), key=lambda a: a.created_at)
            ],
        }

    def pending(self, conversation_id: str) -> list[Approval]:
        return self._approvals.filter(
            lambda a: a.conversation_id == conversation_id and a.status is ApprovalStatus.PENDING
        )

    async def stream(self, request: web.Request, conversation: Conversation) -> web.StreamResponse:
        """The conversation's events as server-sent events, until the browser goes."""
        response = web.StreamResponse(
            headers={
                "Content-Type": "text/event-stream",
                "Cache-Control": "no-cache",
                "X-Accel-Buffering": "no",
            }
        )
        await response.prepare(request)
        queue = self._hub.subscribe(conversation.id)
        try:
            with contextlib.suppress(ConnectionResetError):
                while True:
                    try:
                        event = await asyncio.wait_for(queue.get(), KEEPALIVE_SECONDS)
                    except TimeoutError:
                        await response.write(b": keepalive\n\n")
                        continue
                    await response.write(f"data: {event.model_dump_json()}\n\n".encode())
        finally:
            self._hub.unsubscribe(conversation.id, queue)
        return response
