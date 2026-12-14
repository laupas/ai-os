from tests.web.console import ALICE, BOB, Console


async def test_a_user_sets_their_own_language_and_nobody_elses(tmp_path) -> None:
    async with Console(tmp_path) as c:
        saved = await c.client.put(
            "/api/me/language", json={"language": "pl"}, headers=c.headers(ALICE, write=True)
        )
        assert saved.status == 200
        assert await saved.json() == {"language": "pl"}
        assert c.world.users.get(c.world.alice.id).language == "pl"
        assert c.world.users.get(c.world.bob.id).language is None


async def test_none_goes_back_to_the_installations_language(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        await c.client.put("/api/me/language", json={"language": "de"}, headers=h)
        cleared = await c.client.put("/api/me/language", json={"language": None}, headers=h)
        assert await cleared.json() == {"language": None}
        assert c.world.users.get(c.world.alice.id).language is None


async def test_only_known_languages_are_kept(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(BOB, write=True)
        for body in ({"language": "xx"}, {"language": "German"}, {}):
            response = await c.client.put("/api/me/language", json=body, headers=h)
            assert response.status == 400, body


async def test_saving_needs_the_csrf_header(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.put(
            "/api/me/language", json={"language": "fr"}, headers=c.headers(ALICE)
        )
        assert response.status == 403
