from aiohttp import web

from aios.conversations.conversation_file_error import ConversationFileError
from aios.conversations.conversation_files import ConversationFiles
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.preview_format import PreviewFormat

# A document is shown in a sandbox by the console; opened directly, it is held the
# same way: no scripts, nothing fetched, an origin of its own.
_HELD = "sandbox; default-src 'none'; img-src data:; style-src 'unsafe-inline'; font-src data:"


class ApprovalFileReader:
    """A picture or document an approval names, for whoever may look at the approval.

    Only a file its preview names (`PreviewFormat.FILE`), and only from the
    approval's own conversation, so an approval opens no other file."""

    def __init__(self, files: ConversationFiles) -> None:
        self._files = files

    async def response(self, approval: Approval, reference: str) -> web.Response:
        named = approval.preview.sections if approval.preview else []
        if not any(s.format is PreviewFormat.FILE and s.body == reference for s in named):
            raise web.HTTPNotFound(text="the approval names no such file")
        try:
            mime_type, data = await self._files.file(approval.conversation_id, reference)
        except ConversationFileError as exc:
            raise web.HTTPNotFound(text=str(exc)) from exc
        return web.Response(
            body=data,
            content_type=mime_type,
            charset="utf-8" if mime_type.startswith("text/") else None,
            headers={"Content-Security-Policy": _HELD, "Cache-Control": "private, max-age=300"},
        )
