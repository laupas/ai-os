import asyncio
import base64
from datetime import UTC, datetime

from aios.approvals.tool_input_preview import ToolInputPreview
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console


async def _ask(c: Console, right: Permission) -> asyncio.Task:
    binding = ChannelBinding(channel="web", address=ALICE, thread="t")
    conversation = await c.world.resolver.resolve(binding, c.world.alice)
    asking = asyncio.create_task(
        c.world.approval_service.request(
            conversation.id, binding, f"needs {right}?", ["Yes", "No"], approver_permission=right
        )
    )
    await asyncio.sleep(0.05)
    return asking


async def _listed(c: Console, who: str) -> list[str]:
    response = await c.client.get("/api/approvals", headers=c.headers(who))
    assert response.status == 200
    return [a["question"] for a in (await response.json())["approvals"]]


async def test_each_caller_sees_only_the_approvals_they_may_answer(tmp_path) -> None:
    async with Console(tmp_path) as c:
        tool = await _ask(c, Permission.APPROVE)
        shared = await _ask(c, Permission.MANAGE_SHARED_MEMORIES)
        assert await _listed(c, BOB) == []
        await c.grant("member", Permission.MANAGE_SHARED_MEMORIES)
        assert await _listed(c, BOB) == ["needs manage_shared_memories?"]
        tool.cancel()
        shared.cancel()


async def test_the_right_that_writes_answers_an_agent_writing_without_approve(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_SHARED_MEMORIES)
        asking = await _ask(c, Permission.MANAGE_SHARED_MEMORIES)
        approval_id = c.world.approvals.all()[0].id
        response = await c.client.post(
            f"/api/approvals/{approval_id}",
            json={"answer": "Yes"},
            headers=c.headers(BOB, write=True),
        )
        assert response.status == 200
        assert await asking == "Yes"


async def test_a_picture_an_approval_names_is_shown_to_its_approvers_only(tmp_path) -> None:
    async with Console(tmp_path) as c:
        binding = ChannelBinding(channel="web", address=ALICE, thread="t")
        conversation = await c.world.resolver.resolve(binding, c.world.alice)
        picture = Artifact(
            id="0123456789abcdef",
            conversation_id=conversation.id,
            user_id=c.world.alice.id,
            title="Post picture",
            format=ArtifactFormat.PNG,
            content=base64.b64encode(b"png bytes").decode(),
            created_at=datetime.now(UTC),
        )
        await c.artifacts.put(picture)
        other = picture.model_copy(update={"id": "fedcba9876543210", "conversation_id": "else"})
        await c.artifacts.put(other)
        ref = "aios:artifact/0123456789abcdef"
        preview = ToolInputPreview.of("Post?", {"text": "Hi", "image_url": ref})
        asking = asyncio.create_task(
            c.world.approval_service.request(
                conversation.id, binding, preview.text(), ["Yes", "No"], preview=preview
            )
        )
        await asyncio.sleep(0.05)
        approval_id = c.world.approvals.all()[0].id
        url = f"/api/approvals/{approval_id}/file"
        shown = await c.client.get(url, params={"ref": ref}, headers=c.headers(ALICE))
        assert shown.status == 200 and await shown.read() == b"png bytes"
        assert shown.content_type == "image/png"
        assert "sandbox" in shown.headers["Content-Security-Policy"]
        unnamed = await c.client.get(
            url, params={"ref": "aios:artifact/fedcba9876543210"}, headers=c.headers(ALICE)
        )
        assert unnamed.status == 404
        not_theirs = await c.client.get(url, params={"ref": ref}, headers=c.headers(BOB))
        assert not_theirs.status == 404
        asking.cancel()


async def test_a_skill_proposal_is_listed_to_administrators_and_kept_out_of_its_chat(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        binding = ChannelBinding(channel="web", address=BOB, thread="t")
        conversation = await c.world.resolver.resolve(binding, c.world.bob)
        await c.world.approval_service.submit(
            conversation.id, binding, "Add the skill?", "skill-proposal:1", Permission.ADMINISTER
        )
        assert await _listed(c, ALICE) == ["Add the skill?"]
        assert await _listed(c, BOB) == []
        # Not in the conversation's own view: Bob reads it and may not answer.
        response = await c.client.get(
            f"/api/conversations/{conversation.id}", headers=c.headers(BOB)
        )
        assert response.status == 200
        assert (await response.json())["approvals"] == []
