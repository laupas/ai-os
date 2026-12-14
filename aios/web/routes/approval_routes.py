from aiohttp import web

from aios.approvals.approval_service import ApprovalService
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.storage.collection import Collection
from aios.web.answer_request import AnswerRequest
from aios.web.approval_file_reader import ApprovalFileReader
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class ApprovalRoutes(WebRoutes):
    """Pending approvals from every channel, answerable here. Each caller sees the
    ones they may answer, decided by `ApprovalService` exactly as for a Slack
    button: `approve` for tools and questions, and for an agent's write the right
    that writes that collection, so no separate `approve` is needed for it. A
    spoken answer is taken only for a question an agent asked, never for permission
    to run a tool."""

    def __init__(
        self, approvals: Collection[Approval], service: ApprovalService, files: ApprovalFileReader
    ) -> None:
        self._approvals = approvals
        self._service = service
        self._files = files

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/approvals", self._pending)
        app.router.add_post("/api/approvals/{id}", self._answer)
        app.router.add_get("/api/approvals/{id}/file", self._file)

    async def _pending(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        pending = self._approvals.filter(
            lambda a: (
                a.status is ApprovalStatus.PENDING and self._service.may_answer(caller.user, a)
            )
        )
        pending.sort(key=lambda a: a.created_at, reverse=True)
        return web.json_response(
            {
                "approvals": [
                    {
                        "id": a.id,
                        "conversation_id": a.conversation_id,
                        "channel": a.binding.channel,
                        "question": a.question,
                        "options": a.options,
                        "preview": a.preview.model_dump(mode="json") if a.preview else None,
                        "created_at": a.created_at.isoformat(),
                    }
                    for a in pending
                ]
            }
        )

    async def _file(self, request: web.Request) -> web.Response:
        """A picture or document the approval shows, to whoever may answer it."""
        caller = WebAuth.caller(request)
        approval = self._approvals.get(request.match_info["id"])
        if approval is None or not self._service.may_answer(caller.user, approval):
            raise web.HTTPNotFound(text="no such approval")
        return await self._files.response(approval, request.query.get("ref", ""))

    async def _answer(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, AnswerRequest)
        approval = self._approvals.get(request.match_info["id"])
        if body.voice and approval is not None and not approval.voice_answerable:
            raise web.HTTPForbidden(text="this approval needs a tap, not a spoken answer")
        if not await self._service.answer(request.match_info["id"], body.answer, caller.account):
            raise web.HTTPConflict(text="not pending any more, or you may not answer it")
        return web.json_response({"ok": True})
