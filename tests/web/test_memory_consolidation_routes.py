from datetime import UTC, datetime

from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_outcome import ConsolidationOutcome
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

NOW = datetime(2026, 12, 16, 3, tzinfo=UTC)


async def _passes(c: Console) -> None:
    """A pass of Bob's: one change to his own memories, one to everyone's."""
    stamp = NOW
    await c.memories.put(Memory(id="old", text="Lives in Zurich", user_id="bob", created_at=stamp))
    await c.memories.put(Memory(id="all", text="Office closes at 18:00", created_at=stamp))
    await c.memory_passes.put(
        ConsolidationPass(
            id="p1",
            user_id="bob",
            started_at=NOW,
            outcome=ConsolidationOutcome.CHANGED,
            changes=[
                ConsolidationChange(
                    id="own",
                    action=ConsolidationAction.REMOVE,
                    scope=ConsolidationScope.OWN,
                    memory_ids=["old"],
                    seen={"old": stamp},
                    status=ConsolidationStatus.PENDING,
                ),
                ConsolidationChange(
                    id="shared",
                    action=ConsolidationAction.MERGE,
                    scope=ConsolidationScope.EVERYONE,
                    text="Office closes at 19:00",
                    memory_ids=["all"],
                    seen={"all": stamp},
                    status=ConsolidationStatus.PENDING,
                ),
            ],
        )
    )


async def test_each_user_decides_their_own_and_an_approver_the_shared(tmp_path) -> None:  # type: ignore[no-untyped-def]
    async with Console(tmp_path) as c:
        await _passes(c)

        mine = await (
            await c.client.get("/api/memory-consolidation", headers=c.headers(BOB))
        ).json()
        assert [r["id"] for r in mine] == ["p1"]
        flags = {ch["id"]: ch["may_decide"] for ch in mine[0]["changes"]}
        assert flags == {"own": True, "shared": False}
        review = await (
            await c.client.get("/api/memory-consolidation/review", headers=c.headers(BOB))
        ).json()
        assert [r["change"]["id"] for r in review] == ["own"]

        url = "/api/memory-consolidation/p1/shared/accept"
        assert (await c.client.post(url, headers=c.headers(BOB, write=True))).status == 403
        url = "/api/memory-consolidation/p1/own/accept"
        assert (await c.client.post(url, headers=c.headers(ALICE, write=True))).status == 403

        response = await c.client.post(url, headers=c.headers(BOB, write=True))
        assert response.status == 200, await response.text()
        assert (await response.json())["status"] == "accepted"
        assert c.memories.get("old") is None

        review = await (
            await c.client.get("/api/memory-consolidation/review", headers=c.headers(ALICE))
        ).json()
        assert [r["change"]["id"] for r in review] == ["shared"]
        url = "/api/memory-consolidation/p1/shared/accept"
        response = await c.client.post(url, headers=c.headers(ALICE, write=True))
        assert response.status == 200
        assert c.memories.get("all").text == "Office closes at 19:00"  # type: ignore[union-attr]

        url = "/api/memory-consolidation/p1/own/undo"
        response = await c.client.post(url, headers=c.headers(BOB, write=True))
        assert response.status == 200 and (await response.json())["status"] == "undone"
        assert c.memories.get("old") is not None
        again = await c.client.post(url, headers=c.headers(BOB, write=True))
        assert again.status == 409


async def test_a_change_shows_what_it_touches_before_and_after_it_is_applied(tmp_path) -> None:  # type: ignore[no-untyped-def]
    async with Console(tmp_path) as c:
        await _passes(c)
        await c.memories.put(
            Memory(id="theirs", text="Alice's own", user_id="alice", created_at=NOW)
        )
        run = c.memory_passes.get("p1")
        assert run is not None
        peek = ConsolidationChange(
            id="peek",
            action=ConsolidationAction.MERGE,
            scope=ConsolidationScope.OWN,
            text="Lives in Basel",
            memory_ids=["old", "theirs", "gone"],
            status=ConsolidationStatus.REJECTED,
        )
        await c.memory_passes.put(run.model_copy(update={"changes": [*run.changes, peek]}))

        def touched(body: list, change_id: str) -> list:  # type: ignore[type-arg]
            return next(ch for ch in body[0]["changes"] if ch["id"] == change_id)["touched"]

        url = "/api/memory-consolidation"
        body = await (await c.client.get(url, headers=c.headers(BOB))).json()
        assert [m["text"] for m in touched(body, "own")] == ["Lives in Zurich"]
        assert [m["text"] for m in touched(body, "shared")] == ["Office closes at 18:00"]
        hidden = touched(body, "peek")
        assert [(m["visible"], m["found"]) for m in hidden] == [
            (True, True),
            (False, True),
            (False, False),
        ]
        assert "text" not in hidden[1]

        accept = "/api/memory-consolidation/p1/own/accept"
        assert (await c.client.post(accept, headers=c.headers(BOB, write=True))).status == 200
        body = await (await c.client.get(url, headers=c.headers(BOB))).json()
        assert [m["text"] for m in touched(body, "own")] == ["Lives in Zurich"]


async def test_manage_shared_memories_may_decide_shared_changes(tmp_path) -> None:  # type: ignore[no-untyped-def]
    async with Console(tmp_path) as c:
        await _passes(c)
        await c.grant("member", Permission.CHAT, Permission.MANAGE_SHARED_MEMORIES)

        url = "/api/memory-consolidation/p1/shared/reject"
        response = await c.client.post(url, headers=c.headers(BOB, write=True))

        assert response.status == 200 and (await response.json())["status"] == "rejected"


async def test_passes_of_others_and_the_schedule_are_for_administrators(tmp_path) -> None:  # type: ignore[no-untyped-def]
    async with Console(tmp_path) as c:
        await _passes(c)

        theirs = "/api/memory-consolidation?user=bob"
        assert (await c.client.get(theirs, headers=c.headers(ALICE))).status == 200
        mine = await (
            await c.client.get("/api/memory-consolidation", headers=c.headers(ALICE))
        ).json()
        assert mine == []
        assert (
            await c.client.get("/api/memory-consolidation?user=alice", headers=c.headers(BOB))
        ).status == 403
        status = "/api/memory-consolidation/status"
        assert (await c.client.get(status, headers=c.headers(BOB))).status == 403
        body = await (await c.client.get(status, headers=c.headers(ALICE))).json()
        assert body["enabled"] is False
        assert {u["user_id"] for u in body["users"]} == {"alice", "bob"}
        run = "/api/memory-consolidation/run"
        assert (await c.client.post(run, headers=c.headers(BOB, write=True))).status == 403


async def test_the_opt_in_is_each_user_s_own(tmp_path) -> None:  # type: ignore[no-untyped-def]
    async with Console(tmp_path) as c:
        url = "/api/me/memory-consolidation"
        assert await (await c.client.get(url, headers=c.headers(BOB))).json() == {
            "auto_apply": False
        }

        response = await c.client.put(
            url, json={"auto_apply": True}, headers=c.headers(BOB, write=True)
        )

        assert (await response.json()) == {"auto_apply": True}
        assert c.world.users.get("bob").memory_auto_apply is True  # type: ignore[union-attr]
        assert c.world.users.get("alice").memory_auto_apply is False  # type: ignore[union-attr]
