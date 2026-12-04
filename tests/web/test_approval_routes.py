import asyncio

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
