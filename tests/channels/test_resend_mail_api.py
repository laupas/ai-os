import base64

from aiohttp import web
from aiohttp.test_utils import TestServer

from aios.channels.mail.mail_auth_result import MailAuthResult
from aios.channels.mail.outgoing_mail import OutgoingMail
from aios.channels.mail.resend_mail_api import ResendMailApi


async def _resend(posted: list[dict]) -> TestServer:
    """Resend's endpoints that ai-os uses, with one received mail, e1."""

    async def send(request: web.Request) -> web.Response:
        assert request.headers["Authorization"] == "Bearer re_key"
        posted.append(await request.json())
        return web.json_response({"id": "s1"})

    async def sent(request: web.Request) -> web.Response:
        return web.json_response({"id": "s1", "message_id": "<s1@resend.example>"})

    async def received(request: web.Request) -> web.Response:
        base = str(request.url.origin())
        return web.json_response(
            {
                "id": "e1",
                "to": ["help@in.example.com"],
                "authentication": {"spf": "pass", "dkim": "fail", "dmarc": "nonsense"},
                "raw": {"download_url": f"{base}/raw/e1", "expires_at": "x"},
            }
        )

    async def raw(request: web.Request) -> web.Response:
        assert "Authorization" not in request.headers  # a signed URL gets no key
        return web.Response(body=b"From: a@b\r\n\r\nHi")

    app = web.Application()
    app.router.add_post("/emails", send)
    app.router.add_get("/emails/s1", sent)
    app.router.add_get("/emails/receiving/e1", received)
    app.router.add_get("/raw/e1", raw)
    server = TestServer(app)
    await server.start_server()
    return server


async def test_a_received_mail_comes_with_the_servers_verdict_and_its_raw_bytes() -> None:
    server = await _resend([])
    try:
        api = ResendMailApi("re_key", base_url=str(server.make_url("")))
        mail = await api.received("e1")
        assert mail.raw == b"From: a@b\r\n\r\nHi"
        assert mail.recipients == ["help@in.example.com"]
        assert mail.authentication.spf is MailAuthResult.PASS
        assert mail.authentication.dkim is MailAuthResult.FAIL
        assert mail.authentication.dmarc is MailAuthResult.UNKNOWN
    finally:
        await server.close()


async def test_a_sent_mail_learns_its_message_id_and_carries_the_marks() -> None:
    posted: list[dict] = []
    server = await _resend(posted)
    try:
        api = ResendMailApi("re_key", base_url=str(server.make_url("")))
        sent = await api.send(
            OutgoingMail(
                to="a@example.com",
                sender="ai-os <ai-os@example.com>",
                subject="Re: Hi",
                text="Hello",
                reply_to="help@in.example.com",
                headers={"In-Reply-To": "<m1@x>"},
                attachments=[("r.md", b"# R")],
                auto_submitted="auto-replied",
            )
        )
        assert sent.ok and sent.message_id == "<s1@resend.example>"
        [payload] = posted
        assert payload["headers"] == {
            "X-AI-Generated": "true",
            "Auto-Submitted": "auto-replied",
            "In-Reply-To": "<m1@x>",
        }
        assert payload["reply_to"] == "help@in.example.com"
        assert payload["attachments"] == [
            {"filename": "r.md", "content": base64.b64encode(b"# R").decode()}
        ]
    finally:
        await server.close()
