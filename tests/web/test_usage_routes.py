from datetime import UTC, datetime

from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_usage import TurnUsage
from tests.web.console import ALICE, BOB, Console

PERIOD = "/api/usage?from=2026-11-01&to=2026-11-30"


async def _record(c: Console, user: str, month: int = 11) -> None:
    await c.usage.record(
        TurnUsage(
            at=datetime(2026, month, 5, 12, tzinfo=UTC),
            user_id=user,
            conversation_id="c",
            channel="web",
            agent="orchestrator",
            metrics=TurnMetrics(cost_usd=1.0),
        )
    )


async def test_an_administrator_sees_everyone_a_member_only_themselves(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _record(c, "alice")
        await _record(c, "bob")
        everyone = await (await c.client.get(PERIOD, headers=c.headers(ALICE))).json()
        assert everyone["everyone"] is True and everyone["totals"]["turns"] == 2
        mine = await (await c.client.get(PERIOD, headers=c.headers(BOB))).json()
        assert mine["everyone"] is False
        assert [u["user_id"] for u in mine["users"]] == ["bob"]
        assert mine["totals"]["turns"] == 1
        # Asking for someone else changes nothing for a member.
        theirs = await c.client.get(PERIOD + "&user=alice", headers=c.headers(BOB))
        assert [u["user_id"] for u in (await theirs.json())["users"]] == ["bob"]


async def test_a_period_must_be_valid(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE)
        assert (await c.client.get("/api/usage?from=x&to=2026-11-30", headers=h)).status == 400
        backwards = "/api/usage?from=2026-11-30&to=2026-11-01"
        assert (await c.client.get(backwards, headers=h)).status == 400


async def test_only_an_administrator_deletes_and_it_is_audited(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _record(c, "alice", 10)
        await _record(c, "alice", 11)
        refused = await c.client.delete("/api/usage?before=all", headers=c.headers(BOB, write=True))
        assert refused.status == 403
        done = await c.client.delete(
            "/api/usage?before=2026-11-01", headers=c.headers(ALICE, write=True)
        )
        assert done.status == 200
        left = await c.usage.read(datetime(2026, 1, 1).date(), datetime(2026, 12, 1).date())
        assert [t.at.month for t in left] == [11]
        entries = await c.usage_trail.entries()
        assert (entries[0].area, entries[0].detail) == ("usage", "before 2026-11")
