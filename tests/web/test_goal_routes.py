from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.users.default_groups import DefaultGroups
from tests.web.console import ALICE, BOB, Console

CAROL = "carol@example.com"


async def _carol(c: Console) -> User:
    """A member in no team with Bob, signed in to the console."""
    from aios.entities.users.channel_account import ChannelAccount

    carol = User(
        id="carol",
        name="Carol",
        accounts=[ChannelAccount(channel="web", address=CAROL)],
        group_ids=[DefaultGroups.MEMBER],
    )
    await c.world.users.put(carol)
    return carol


async def _create(c: Console, email: str, **body: object) -> dict:
    response = await c.client.post(
        "/api/goals", json={"title": "Find a plumber", **body}, headers=c.headers(email, write=True)
    )
    assert response.status == 201, await response.text()
    return await response.json()


async def test_moving_a_goal_on_the_board_is_audited_and_logged(tmp_path) -> None:
    async with Console(tmp_path) as c:
        goal = await _create(c, BOB, due_on="2027-01-31")

        moved = await c.client.patch(
            f"/api/goals/{goal['id']}", json={"state": "done"}, headers=c.headers(BOB, write=True)
        )

        assert moved.status == 200
        assert (await moved.json())["state"] == "done"
        entries = await c.goal_trail.entries()
        changed = [e for e in entries if e.action == "changed"]
        [entry] = changed
        assert (entry.area, entry.item, entry.fields) == ("goals", goal["id"], ["state"])
        assert entry.detail == 'state: "open" → "done"'
        assert entry.actor == "Bob"
        assert any(e.action == "created" for e in entries)
        read = await (await c.client.get(f"/api/goals/{goal['id']}", headers=c.headers(BOB))).json()
        assert read["log"][0]["kind"] == "state" and read["log"][0]["author"] == "bob"
        assert read["ended_at"] is not None


async def test_a_note_is_logged_but_not_audited_as_a_change(tmp_path) -> None:
    async with Console(tmp_path) as c:
        goal = await _create(c, BOB)

        noted = await c.client.post(
            f"/api/goals/{goal['id']}/log",
            json={"text": "Called two plumbers."},
            headers=c.headers(BOB, write=True),
        )

        assert noted.status == 201
        assert [e.action for e in await c.goal_trail.entries()] == ["created"]
        read = await (await c.client.get(f"/api/goals/{goal['id']}", headers=c.headers(BOB))).json()
        assert read["log"][0]["text"] == "Called two plumbers."


async def test_other_peoples_goals_are_hidden_without_a_right(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        goal = await _create(c, CAROL)
        path = f"/api/goals/{goal['id']}"

        listed = await (await c.client.get("/api/goals", headers=c.headers(BOB))).json()
        read = await c.client.get(path, headers=c.headers(BOB))
        changed = await c.client.patch(
            path, json={"state": "dropped"}, headers=c.headers(BOB, write=True)
        )

        assert listed["goals"] == []
        assert read.status == 404 and changed.status == 404


async def test_view_goals_sees_and_manage_goals_changes_everyones(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        goal = await _create(c, CAROL)
        path = f"/api/goals/{goal['id']}"

        await c.grant("member", Permission.VIEW_GOALS)
        assert (await c.client.get(path, headers=c.headers(BOB))).status == 200
        refused = await c.client.patch(
            path, json={"state": "dropped"}, headers=c.headers(BOB, write=True)
        )
        assert refused.status == 403

        await c.grant("member", Permission.MANAGE_GOALS)
        allowed = await c.client.patch(
            path, json={"state": "dropped"}, headers=c.headers(BOB, write=True)
        )
        assert allowed.status == 200


async def test_a_goal_for_someone_else_follows_the_rights_of_messaging_them(tmp_path) -> None:
    async with Console(tmp_path) as c:
        carol = await _carol(c)

        # Bob may not message Carol unasked, and cannot approve: refused.
        refused = await c.client.post(
            "/api/goals",
            json={"title": "x", "owner": f"user:{carol.id}"},
            headers=c.headers(BOB, write=True),
        )
        assert refused.status == 403
        # Alice could approve that message: she may.
        made = await _create(c, ALICE, owner=f"user:{carol.id}")
        assert made["owner_user_id"] == "carol" and made["created_by"] == "alice"
        # A team of one's own is free.
        await c.world.teams.put(Team(id="home", name="Home"))
        bob = c.world.users.get("bob")
        assert bob is not None
        await c.world.users.put(bob.model_copy(update={"team_ids": ["home"]}))
        team = await _create(c, BOB, owner="team:home")
        assert team["owner_team_id"] == "home" and team["owner_name"] == "Home"
        unknown = await c.client.post(
            "/api/goals",
            json={"title": "x", "owner": "team:nope"},
            headers=c.headers(BOB, write=True),
        )
        assert unknown.status == 400


async def test_a_conversation_is_attached_by_a_participant_and_listed_on_the_goal(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        goal = await _create(c, BOB)
        bob = c.world.users.get("bob")
        assert bob is not None
        conversation = await c.world.resolver.resolve(
            ChannelBinding(channel="web", address=BOB, thread="t1"), bob
        )
        path = f"/api/conversations/{conversation.id}/goal"

        stranger = await c.client.put(
            path, json={"goal_id": goal["id"]}, headers=c.headers(CAROL, write=True)
        )
        attached = await c.client.put(
            path, json={"goal_id": goal["id"]}, headers=c.headers(BOB, write=True)
        )

        assert stranger.status == 404  # not hers to read
        assert attached.status == 200
        listed = await (
            await c.client.get(f"/api/conversations?goal={goal['id']}", headers=c.headers(BOB))
        ).json()
        assert [r["id"] for r in listed["conversations"]] == [conversation.id]
        assert listed["conversations"][0]["goal_id"] == goal["id"]
        read = await (await c.client.get(f"/api/goals/{goal['id']}", headers=c.headers(BOB))).json()
        assert [x["id"] for x in read["conversations"]] == [conversation.id]
        assert read["log"][0]["kind"] == "attached"

        detached = await c.client.put(
            path, json={"goal_id": None}, headers=c.headers(BOB, write=True)
        )
        assert detached.status == 200
        stored = c.world.conversations.get(conversation.id)
        assert stored is not None and stored.goal_id is None


async def test_a_conversation_is_not_put_on_a_goal_the_caller_may_not_change(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        goal = await _create(c, CAROL)
        bob = c.world.users.get("bob")
        assert bob is not None
        conversation = await c.world.resolver.resolve(
            ChannelBinding(channel="web", address=BOB, thread="t1"), bob
        )

        response = await c.client.put(
            f"/api/conversations/{conversation.id}/goal",
            json={"goal_id": goal["id"]},
            headers=c.headers(BOB, write=True),
        )

        assert response.status == 404
        stored = c.world.conversations.get(conversation.id)
        assert stored is not None and stored.goal_id is None


async def _owner_keys(c: Console, email: str) -> set[str]:
    listed = await (await c.client.get("/api/goals", headers=c.headers(email))).json()
    return {o["key"] for o in listed["owners"]}


async def test_the_owner_picker_names_nobody_outside_the_callers_teams(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        await c.world.teams.put(Team(id="home", name="Home"))
        await c.world.teams.put(Team(id="hr", name="HR"))
        bob = c.world.users.get("bob")
        assert bob is not None
        await c.world.users.put(bob.model_copy(update={"team_ids": ["home"]}))
        dave = User(id="dave", name="Dave", team_ids=["home"], group_ids=[DefaultGroups.MEMBER])
        await c.world.users.put(dave)

        # A member: themselves and their own team, no people.
        assert await _owner_keys(c, BOB) == {"", "team:home"}
        # An approver: also the people they share a team with, but not Carol or HR.
        await c.grant("member", Permission.APPROVE)
        assert await _owner_keys(c, BOB) == {"", "team:home", "user:dave"}
        # manage_goals (and so an administrator) sees and changes everyone's: all.
        assert {"user:carol", "user:dave", "team:hr"} <= await _owner_keys(c, ALICE)
        await c.grant("member", Permission.MANAGE_GOALS)
        assert {"user:carol", "team:hr"} <= await _owner_keys(c, BOB)


async def test_an_approver_gives_goals_only_to_people_they_share_a_team_with(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _carol(c)
        await c.world.teams.put(Team(id="home", name="Home"))
        await c.world.teams.put(Team(id="hr", name="HR"))
        bob = c.world.users.get("bob")
        assert bob is not None
        await c.world.users.put(bob.model_copy(update={"team_ids": ["home"]}))
        dave = User(id="dave", name="Dave", team_ids=["home", "hr"], group_ids=["member"])
        await c.world.users.put(dave)
        carol = c.world.users.get("carol")
        assert carol is not None
        await c.world.users.put(carol.model_copy(update={"team_ids": ["hr"]}))
        await c.grant("member", Permission.APPROVE)

        async def give(owner: str) -> int:
            response = await c.client.post(
                "/api/goals",
                json={"title": "x", "owner": owner},
                headers=c.headers(BOB, write=True),
            )
            return response.status

        # A teammate: Bob could answer their questions, so he may.
        assert await give("user:dave") == 201
        # Carol and the team HR (Carol is in it) are outside Bob's teams: refused.
        assert await give("user:carol") == 403
        assert await give("team:hr") == 403
        # manage_goals gives goals to anyone.
        await c.grant("member", Permission.MANAGE_GOALS)
        assert await give("user:carol") == 201
