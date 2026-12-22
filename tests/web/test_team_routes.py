import json
from datetime import UTC, datetime

from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.users.team import Team
from tests.web.console import ALICE, BOB, Console

NOW = datetime(2026, 12, 8, tzinfo=UTC)


async def _team(c: Console, members: list[str]) -> None:
    await c.world.teams.put(Team(id="sales", name="Sales"))
    for user_id in members:
        user = c.world.users.get(user_id)
        assert user is not None
        await c.world.users.put(user.model_copy(update={"team_ids": ["sales"]}))


async def _conversation(c: Console, participants: list[str], team_ids: list[str]) -> str:
    await c.world.conversations.put(
        Conversation(
            id="conv",
            participants=participants,
            team_ids=team_ids,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    return "conv"


async def test_an_administrator_makes_a_team_with_members(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.post(
            "/api/teams",
            json={"name": "Sales Team", "member_ids": ["bob"]},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 201
        row = await response.json()
        assert row["id"] == "sales_team"
        assert row["members"] == [{"id": "bob", "name": "Bob"}]
        assert c.world.users.get("bob").team_ids == ["sales_team"]  # type: ignore[union-attr]

        saved = await c.client.put(
            "/api/teams/sales_team",
            json={"name": "Sales", "member_ids": ["alice"]},
            headers=c.headers(ALICE, write=True),
        )
        assert saved.status == 200
        assert c.world.users.get("bob").team_ids == []  # type: ignore[union-attr]
        assert c.world.users.get("alice").team_ids == ["sales_team"]  # type: ignore[union-attr]


async def test_only_an_administrator_manages_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        h = c.headers(BOB, write=True)
        assert (await c.client.post("/api/teams", json={"name": "X"}, headers=h)).status == 403
        assert (await c.client.put("/api/teams/sales", json={"name": "X"}, headers=h)).status == 403
        assert (await c.client.delete("/api/teams/sales", headers=h)).status == 403


async def test_a_member_lists_only_their_own_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        await c.world.teams.put(Team(id="hr", name="HR"))
        bob = await (await c.client.get("/api/teams", headers=c.headers(BOB))).json()
        assert [t["id"] for t in bob["teams"]] == ["sales"]
        alice = await (await c.client.get("/api/teams", headers=c.headers(ALICE))).json()
        assert sorted(t["id"] for t in alice["teams"]) == ["hr", "sales"]


async def test_a_team_with_memories_is_not_deleted(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        await _conversation(c, ["alice"], ["sales"])
        await c.memories.put(Memory(id="m", text="x", team_id="sales"))
        h = c.headers(ALICE, write=True)
        assert (await c.client.delete("/api/teams/sales", headers=h)).status == 409
        await c.memories.delete("m")
        assert (await c.client.delete("/api/teams/sales", headers=h)).status == 200
        assert c.world.teams.get("sales") is None
        assert c.world.users.get("bob").team_ids == []  # type: ignore[union-attr]
        assert c.world.conversations.get("conv").team_ids == []  # type: ignore[union-attr]


async def test_a_user_save_keeps_only_known_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.world.users.get("bob")
        assert bob is not None
        body = {**bob.model_dump(mode="json"), "team_ids": ["nope"]}
        response = await c.client.put(
            "/api/settings/users/bob",
            json={"text": json.dumps(body)},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 400


async def test_team_members_read_and_write_its_memories(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        h = c.headers(BOB, write=True)
        made = await c.client.post(
            "/api/memories", json={"text": "we quote in CHF", "team_id": "sales"}, headers=h
        )
        assert made.status == 201
        memory = await made.json()
        assert memory["user_id"] is None and memory["team_id"] == "sales"
        listed = await (await c.client.get("/api/memories", headers=c.headers(BOB))).json()
        assert [(m["text"], m["editable"]) for m in listed["memories"]] == [
            ("we quote in CHF", True)
        ]
        assert listed["teams"] == [{"id": "sales", "name": "Sales"}]
        # A user and a team at once is refused.
        both = await c.client.post(
            "/api/memories", json={"text": "x", "user_id": "bob", "team_id": "sales"}, headers=h
        )
        assert both.status == 400


async def test_others_neither_see_nor_write_a_teams_memories(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["alice"])
        await c.memories.put(Memory(id="m", text="secret", team_id="sales"))
        h = c.headers(BOB, write=True)
        listed = await (await c.client.get("/api/memories", headers=c.headers(BOB))).json()
        assert listed["memories"] == []
        refused = await c.client.post(
            "/api/memories", json={"text": "x", "team_id": "sales"}, headers=h
        )
        assert refused.status == 403
        hidden = await c.client.put(
            "/api/memories/m", json={"text": "y", "team_id": "sales"}, headers=h
        )
        assert hidden.status == 404


async def test_a_teams_preferences_go_into_its_members_prompt(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        await c.memories.put(
            Memory(id="m", kind="preference", text="Offers in CHF.", team_id="sales")
        )
        bob = await (await c.client.get("/api/memories/prompt", headers=c.headers(BOB))).json()
        assert "## Shared in the team Sales" in bob["text"]
        assert "Offers in CHF." in bob["text"]
        alice = await (await c.client.get("/api/memories/prompt", headers=c.headers(ALICE))).json()
        assert "Offers in CHF." not in alice["text"]


async def test_a_conversation_shared_with_a_team_is_read_by_its_members(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        await _conversation(c, ["alice"], [])
        h = c.headers(BOB, write=True)
        assert (await c.client.get("/api/conversations/conv", headers=h)).status == 404

        shared = await c.client.put(
            "/api/conversations/conv/teams",
            json={"team_ids": ["sales"]},
            headers=c.headers(ALICE, write=True),
        )
        assert shared.status == 200
        read = await c.client.get("/api/conversations/conv", headers=h)
        assert read.status == 200
        assert (await read.json())["team_ids"] == ["sales"]
        # Reading is not taking part: a member neither deletes nor reshares it.
        assert (await c.client.delete("/api/conversations/conv", headers=h)).status == 403
        assert (
            await c.client.put("/api/conversations/conv/teams", json={"team_ids": []}, headers=h)
        ).status == 403


async def test_a_participant_shares_only_with_their_own_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["alice"])
        await _conversation(c, ["bob"], [])
        response = await c.client.put(
            "/api/conversations/conv/teams",
            json={"team_ids": ["sales"]},
            headers=c.headers(BOB, write=True),
        )
        assert response.status == 403
        unknown = await c.client.put(
            "/api/conversations/conv/teams",
            json={"team_ids": ["nope"]},
            headers=c.headers(BOB, write=True),
        )
        assert unknown.status == 400


async def test_a_trigger_is_shared_only_with_a_team_of_its_user(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["bob"])
        body = {"name": "brief", "prompt": "brief me", "cron": ["0 7 * * *"]}
        h = c.headers(ALICE, write=True)
        refused = await c.client.post(
            "/api/triggers", json={**body, "user_id": "alice", "team_id": "sales"}, headers=h
        )
        assert refused.status == 400
        made = await c.client.post(
            "/api/triggers", json={**body, "user_id": "bob", "team_id": "sales"}, headers=h
        )
        assert made.status == 201


async def test_a_member_sees_their_teammates_names_but_no_ids(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _team(c, ["alice", "bob"])
        bob = await (await c.client.get("/api/teams", headers=c.headers(BOB))).json()
        assert bob["teams"][0]["members"] == [{"name": "Alice"}, {"name": "Bob"}]
        alice = await (await c.client.get("/api/teams", headers=c.headers(ALICE))).json()
        assert alice["teams"][0]["members"] == [
            {"id": "alice", "name": "Alice"},
            {"id": "bob", "name": "Bob"},
        ]
