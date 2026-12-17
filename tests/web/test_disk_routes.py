from tests.web.console import ALICE, BOB, Console


async def test_an_administrator_sees_the_folders_and_their_sizes(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE)
        (tmp_path / "data" / "users").mkdir(parents=True, exist_ok=True)
        (tmp_path / "data" / "users" / "alice.json").write_text("secret contents")
        roots = await (await c.client.get("/api/disk", headers=h)).json()
        assert [r["name"] for r in roots] == ["data", "config", "storages"]
        listing = await (await c.client.get("/api/disk/data?path=users", headers=h)).json()
        names = {e["name"]: e for e in listing["entries"]}
        assert names["alice.json"]["size"] == len("secret contents")
        assert "secret contents" not in str(listing)
        assert (await c.client.get("/api/disk/data?path=../x", headers=h)).status == 400
        assert (await c.client.get("/api/disk/home", headers=h)).status == 404
        assert (await c.client.get("/api/disk/data?path=nope", headers=h)).status == 404


async def test_only_administrators_look(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await c.client.get("/api/disk", headers=c.headers(BOB))).status == 403
        bob = await c.client.get("/api/disk/data", headers=c.headers(BOB))
        assert bob.status == 403
