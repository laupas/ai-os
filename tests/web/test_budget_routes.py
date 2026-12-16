from datetime import UTC, datetime

from aios.entities.usage.turn_metrics import TurnMetrics
from aios.entities.usage.turn_usage import TurnUsage
from tests.web.console import ALICE, BOB, Console

BUDGETS = """channels: [web]
budgets:
  users:
    alice: {day: 2}
    bob: {day: 1, month: 10}
  groups:
    owner: {month: 5, per_member: true}
  agents:
    research: {day: 3}
"""


async def _spend(c: Console, user: str, usd: float) -> None:
    await c.usage.record(
        TurnUsage(
            at=datetime(2026, 10, 7, 12, tzinfo=UTC),
            user_id=user,
            conversation_id="c",
            channel="web",
            agent="orchestrator",
            metrics=TurnMetrics(cost_usd=usd),
        )
    )


def _set(c: Console) -> None:
    c.config_file.write_text(BUDGETS)
    c.live_config.apply(c.config_file.read_text())


async def test_an_administrator_sees_every_budget_a_member_their_own(tmp_path) -> None:
    async with Console(tmp_path) as c:
        _set(c)
        await _spend(c, "bob", 0.5)
        everyone = await (await c.client.get("/api/budgets", headers=c.headers(ALICE))).json()
        assert everyone["everyone"] is True and everyone["estimated"] is True
        labels = {b["label"] for b in everyone["budgets"]}
        assert {
            "user alice, day",
            "user bob, day",
            "user bob, month",
            "group owner (per member, alice), month",
            "agent research, day",
        } <= labels
        assert everyone["extensions"] == []
        by_label = {b["label"]: b for b in everyone["budgets"]}
        alice = c.world.users.get("alice")
        owners = c.world.groups.get("owner")
        assert alice and owners
        assert by_label["user alice, day"]["target_name"] == alice.name
        per_member = by_label["group owner (per member, alice), month"]
        assert (per_member["target_name"], per_member["user_name"]) == (owners.name, alice.name)
        assert by_label["agent research, day"]["target_name"] == "research"
        mine = await (await c.client.get("/api/budgets", headers=c.headers(BOB))).json()
        assert mine["everyone"] is False and "extensions" not in mine
        assert [(b["label"], b["spent_usd"], b["limit_usd"]) for b in mine["budgets"]] == [
            ("user bob, day", 0.5, 1.0),
            ("user bob, month", 0.5, 10.0),
        ]


async def test_only_an_administrator_grants_an_extension_and_it_is_audited(tmp_path) -> None:
    async with Console(tmp_path) as c:
        _set(c)
        body = {
            "scope": "user",
            "target": "bob",
            "period": "day",
            "amount_usd": 2.5,
            "reason": "the quarterly report",
        }
        refused = await c.client.post(
            "/api/budgets/extensions", json=body, headers=c.headers(BOB, write=True)
        )
        assert refused.status == 403
        granted = await c.client.post(
            "/api/budgets/extensions", json=body, headers=c.headers(ALICE, write=True)
        )
        assert granted.status == 201
        extension = await granted.json()
        assert extension["granted_by"] == "alice" and extension["period_start"] == "2026-10-07"
        mine = await (await c.client.get("/api/budgets", headers=c.headers(BOB))).json()
        assert mine["budgets"][0]["allowance_usd"] == 3.5
        [entry] = await c.budget_trail.entries()
        assert (entry.area, entry.action) == ("budget-extensions", "created")
        revoked = await c.client.delete(
            f"/api/budgets/extensions/{extension['id']}", headers=c.headers(ALICE, write=True)
        )
        assert revoked.status == 200
        assert len(await c.budget_trail.entries()) == 2


async def test_an_extension_must_name_a_budget_that_is_set(tmp_path) -> None:
    async with Console(tmp_path) as c:
        _set(c)
        h = c.headers(ALICE, write=True)
        base = {"scope": "user", "target": "bob", "period": "day", "amount_usd": 1, "reason": "x"}
        for wrong in (
            {"target": "carol"},
            {"scope": "agent", "target": "research", "period": "month"},
            {"scope": "group", "target": "owner", "period": "month"},  # per member: whose?
            {"amount_usd": 0},
            {"reason": ""},
        ):
            response = await c.client.post(
                "/api/budgets/extensions", json={**base, **wrong}, headers=h
            )
            assert response.status == 400, wrong
        member = {"scope": "group", "target": "owner", "period": "month", "user_id": "alice"}
        ok = await c.client.post("/api/budgets/extensions", json={**base, **member}, headers=h)
        assert ok.status == 201
