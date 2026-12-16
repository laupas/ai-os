import asyncio
import base64
import io

from PIL import Image

from aios.entities.users.permission import Permission
from tests.fakes.fake_engine import FakeEngine
from tests.web.console import ALICE, BOB, Console
from tests.web.test_embeds import PICK, _bearer, _connect, _settle, _setup


def _png(size: tuple[int, int] = (40, 30)) -> str:
    out = io.BytesIO()
    Image.new("RGB", size, "green").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


async def _started(c: Console, body: dict, email: str = ALICE) -> str:
    response = await c.client.post("/api/conversations", json=body, headers=c.headers(email, True))
    assert response.status == 201, await response.text()
    return (await response.json())["id"]


async def test_an_image_reaches_the_agent_and_is_shown_with_the_message(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        cid = await _started(c, {"text": "What is this?", "images": [{"data": _png()}]})
        await _settle(c, engine, 1)

        request = engine.requests[0]
        assert request.text == "What is this?"
        assert [(i.mime_type, i.width, i.height) for i in request.images] == [
            ("image/jpeg", 40, 30)
        ]
        read = await (
            await c.client.get(f"/api/conversations/{cid}", headers=c.headers(ALICE))
        ).json()
        images = read["messages"][0]["images"]
        assert len(images) == 1 and images[0]["mime_type"] == "image/jpeg"

        shown = await c.client.get(
            f"/api/conversations/{cid}/images/{images[0]['id']}", headers=c.headers(ALICE)
        )
        assert shown.status == 200
        assert shown.content_type == "image/jpeg"
        assert Image.open(io.BytesIO(await shown.read())).size == (40, 30)


async def test_an_image_alone_is_a_message(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        cid = await _started(c, {"images": [{"data": _png()}]})
        await _settle(c, engine, 1)
        assert engine.requests[0].text == "" and len(engine.requests[0].images) == 1
        listed = await (await c.client.get("/api/conversations", headers=c.headers(ALICE))).json()
        assert listed["conversations"][0]["id"] == cid
        assert "Image" in listed["conversations"][0]["preview"]


async def test_a_message_needs_text_or_an_image(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.post(
            "/api/conversations", json={"text": " "}, headers=c.headers(ALICE, True)
        )
        assert response.status == 400


async def test_what_is_not_an_image_is_not_given_to_the_agent(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        junk = base64.b64encode(b"not an image").decode()
        cid = await _started(c, {"images": [{"data": junk}]})
        await asyncio.sleep(0.05)
        assert engine.requests == []
        read = await (
            await c.client.get(f"/api/conversations/{cid}", headers=c.headers(ALICE))
        ).json()
        assert read["messages"][-1]["text"] == "I could not open that image."

        cid = await _started(c, {"text": "and this?", "images": [{"data": junk}]})
        await _settle(c, engine, 1)
        assert engine.requests[0].images == []
        assert "could not be opened as an image" in engine.requests[0].text


async def test_an_image_is_only_shown_to_those_who_read_its_conversation(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        cid = await _started(c, {"images": [{"data": _png()}]})
        other = await _started(c, {"text": "another"}, BOB)
        await _settle(c, engine, 2)
        read = await (
            await c.client.get(f"/api/conversations/{cid}", headers=c.headers(ALICE))
        ).json()
        image_id = read["messages"][0]["images"][0]["id"]

        foreign = await c.client.get(
            f"/api/conversations/{cid}/images/{image_id}", headers=c.headers(BOB)
        )
        elsewhere = await c.client.get(
            f"/api/conversations/{other}/images/{image_id}", headers=c.headers(BOB)
        )
        assert foreign.status == 404 and elsewhere.status == 404


async def test_deleting_a_conversation_deletes_its_images(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        cid = await _started(c, {"images": [{"data": _png()}]})
        await _settle(c, engine, 1)
        image_id = engine.requests[0].images[0].id

        await c.client.delete(f"/api/conversations/{cid}", headers=c.headers(ALICE, True))

        assert await c.images.get(image_id) is None


async def test_an_embed_takes_images_only_when_it_allows_them(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine=engine, auth=PICK) as c:
        await _setup(c)
        token = await _connect(c)
        body = {"text": "look", "images": [{"data": _png()}]}

        refused = await c.client.post("/embed/qms/conversations", json=body, headers=_bearer(token))
        assert refused.status == 403

        await _setup(c, allow_images=True)
        info = await (await c.client.get("/embed/qms/info")).json()
        assert info["images"] is True and info["voice"] is False
        started = await c.client.post("/embed/qms/conversations", json=body, headers=_bearer(token))
        assert started.status == 201
        cid = (await started.json())["id"]
        await _settle(c, engine, 1)
        assert len(engine.requests[0].images) == 1
        read = await (
            await c.client.get(f"/embed/qms/conversations/{cid}", headers=_bearer(token))
        ).json()
        image_id = read["messages"][0]["images"][0]["id"]
        shown = await c.client.get(
            f"/embed/qms/conversations/{cid}/images/{image_id}", headers=_bearer(token)
        )
        assert shown.status == 200 and shown.content_type == "image/jpeg"


async def test_an_embed_transcribes_only_when_it_allows_voice_and_the_caller_may(
    tmp_path,
) -> None:
    async with Console(tmp_path, auth=PICK) as c:
        await _setup(c)
        token = await _connect(c)
        audio = {**_bearer(token), "Content-Type": "audio/webm"}

        status = await (await c.client.get("/embed/qms/voice", headers=_bearer(token))).json()
        assert status["available"] is False
        refused = await c.client.post("/embed/qms/voice/transcriptions", data=b"x", headers=audio)
        assert refused.status == 403

        await _setup(c, allow_voice=True)
        no_right = await c.client.post("/embed/qms/voice/transcriptions", data=b"x", headers=audio)
        assert no_right.status == 403

        await c.grant("member", Permission.VOICE)
        status = await (await c.client.get("/embed/qms/voice", headers=_bearer(token))).json()
        assert status["available"] is True
        heard = await c.client.post("/embed/qms/voice/transcriptions", data=b"x", headers=audio)
        assert heard.status == 200
        assert "text" in await heard.json()


def _xlsx() -> str:
    from aios.tools.sheet_spec import SheetSpec
    from aios.tools.spreadsheet_writer import SpreadsheetWriter

    data = SpreadsheetWriter().write("Budget", [SheetSpec(rows=[["Rent", 1200]])])
    return base64.b64encode(data).decode()


async def test_a_workbook_reaches_the_agent_and_is_only_downloaded(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        cid = await _started(c, {"text": "Sum it", "files": [{"data": _xlsx(), "name": "B.xlsx"}]})
        await _settle(c, engine, 1)

        [document] = engine.requests[0].documents
        assert document.format.value == "xlsx" and document.title == "B"
        read = await (
            await c.client.get(f"/api/conversations/{cid}", headers=c.headers(ALICE))
        ).json()
        card = next(m for m in read["messages"] if m.get("artifact"))
        assert card["artifact"]["format"] == "xlsx"
        kept = await c.artifacts.get(card["artifact"]["id"])
        assert kept is not None and kept.from_person and kept.file_name == "B.xlsx"


async def test_a_file_that_is_no_document_is_named_to_the_agent(tmp_path) -> None:
    engine = FakeEngine()
    async with Console(tmp_path, engine) as c:
        junk = base64.b64encode(b"MZ\x90\x00\x03\x00\x00\x00\x04").decode()
        await _started(c, {"files": [{"data": junk, "name": "tool.exe"}]})
        await _settle(c, engine, 1)
        assert engine.requests[0].documents == []
        assert "Not opened" in engine.requests[0].text and "tool.exe" in engine.requests[0].text
