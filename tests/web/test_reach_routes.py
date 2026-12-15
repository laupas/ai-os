from tests.web.console import ALICE, BOB, Console


async def test_a_user_sees_where_they_can_be_reached(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.get("/api/me/reach", headers=c.headers(ALICE))
        assert response.status == 200
        shown = await response.json()
        assert shown["runs"] is None and shown["questions"] is None
        assert shown["console"] is True
        assert "web" not in shown["channels"]  # the console is never a choice


async def test_a_user_sets_their_own_choice_and_nobody_elses(tmp_path) -> None:
    async with Console(tmp_path) as c:
        saved = await c.client.put(
            "/api/me/reach",
            json={"runs": [], "questions": None},
            headers=c.headers(ALICE, write=True),
        )
        assert saved.status == 200
        assert (await saved.json())["runs"] == []
        assert c.world.users.get(c.world.alice.id).reach.runs == []
        assert c.world.users.get(c.world.bob.id).reach.runs is None


async def test_only_chat_channels_that_can_start_a_conversation_are_kept(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(BOB, write=True)
        # web is always there; the console's slack cannot start one; nosuch is not on.
        for runs in (["web"], ["slack"], ["nosuch"]):
            response = await c.client.put("/api/me/reach", json={"runs": runs}, headers=h)
            assert response.status == 400, runs


async def test_saving_needs_the_csrf_header(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.put("/api/me/reach", json={"runs": []}, headers=c.headers(ALICE))
        assert response.status == 403


async def test_messages_name_one_way_that_reaches_the_user(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        shown = await (await c.client.get("/api/me/reach", headers=h)).json()
        assert shown["owner"] is True and "messages" in shown and "system" in shown
        assert (
            await c.client.put("/api/me/reach", json={"messages": ["slack"]}, headers=h)
        ).status == 400  # not a way a message goes out
        assert (
            await c.client.put("/api/me/reach", json={"messages": ["a", "b"]}, headers=h)
        ).status == 400  # one way only
        if "signal" in shown["ways"]:
            saved = await c.client.put("/api/me/reach", json={"messages": ["signal"]}, headers=h)
            assert saved.status == 200
            assert c.world.users.get(c.world.alice.id).reach.messages == ["signal"]
