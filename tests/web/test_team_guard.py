from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

TEAM = {"name": "Family", "id": "family", "member_ids": ["bob"]}


async def test_a_team_manager_does_not_change_a_team_whose_questions_somebody_answers(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_TEAMS)
        bob = c.headers(BOB, write=True)
        made = await c.client.post("/api/teams", json=TEAM, headers=bob)
        assert made.status == 201, await made.text()
        alice = c.world.users.get("alice")
        assert alice is not None
        # Alice answers the questions of her teams; joining Bob's is an administrator's call.
        joined = await c.client.put(
            "/api/teams/family", json={**TEAM, "member_ids": ["bob", "alice"]}, headers=bob
        )
        assert joined.status == 403 and "approve_team" in await joined.text()
        admin = await c.client.put(
            "/api/teams/family",
            json={**TEAM, "member_ids": ["bob", "alice"]},
            headers=c.headers(ALICE, write=True),
        )
        assert admin.status == 200
        # Now somebody answers Family's questions: its members change only by an administrator.
        left = await c.client.put(
            "/api/teams/family", json={**TEAM, "member_ids": ["alice"]}, headers=bob
        )
        assert left.status == 403
