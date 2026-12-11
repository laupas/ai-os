from datetime import timedelta

from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_status import ApprovalStatus
from aios.entities.conversations.channel_binding import ChannelBinding
from tests.web.console import ALICE, BOB, Console


async def test_an_administrator_saves_the_section_and_runs_the_cleanup(tmp_path) -> None:
    async with Console(tmp_path) as c:
        old = c.world.clock.now() - timedelta(days=90)
        await c.world.approvals.put(
            Approval(
                id="a1",
                conversation_id="c1",
                binding=ChannelBinding(channel="web", address="alice", thread="t"),
                question="?",
                options=["Yes", "No"],
                status=ApprovalStatus.ANSWERED,
                created_at=old,
                answered_at=old,
            )
        )
        status = await (await c.client.get("/api/cleanup", headers=c.headers(ALICE))).json()
        assert status["enabled"] is False and status["days"] == {"approvals": None}

        response = await c.client.put(
            "/api/settings/sections/cleanup",
            json={"value": {"enabled": False, "approvals": 30}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200, await response.text()

        response = await c.client.post("/api/cleanup/run", headers=c.headers(ALICE, write=True))
        status = await response.json()
        assert status["last"]["removed"] == {"approvals": 1}
        assert c.world.approvals.get("a1") is None


async def test_someone_who_is_not_an_administrator_gets_nothing(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await c.client.get("/api/cleanup", headers=c.headers(BOB))).status == 403
        response = await c.client.post("/api/cleanup/run", headers=c.headers(BOB, write=True))
        assert response.status == 403
