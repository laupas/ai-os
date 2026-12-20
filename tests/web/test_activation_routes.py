from datetime import timedelta

from aios.conversations.thread_opener import ThreadOpener
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

ACTIVATE = {"permissions": ["administer"], "hours": 4, "reason": "fix a trigger"}


async def test_an_administrator_holds_administer_only_while_activated(
    tmp_path, monkeypatch
) -> None:
    told: list[tuple[str, str]] = []

    async def opened(self, user, title, channels=None, *, kind=None, skip=None):  # type: ignore[no-untyped-def]
        told.append((user.id, title))
        return []

    monkeypatch.setattr(ThreadOpener, "open", opened)
    async with Console(tmp_path) as c:
        c.world.activations.enforced = True
        await c.grant("member", Permission.ADMINISTER)  # Bob could activate it too
        admin_only = "/api/allow-rules"
        assert (await c.client.get(admin_only, headers=c.headers(ALICE))).status == 403
        shown = await (await c.client.get("/api/me/activation", headers=c.headers(ALICE))).json()
        assert "administer" in shown["activatable"] and shown["activation"] is None

        made = await c.client.post(
            "/api/me/activation", json=ACTIVATE, headers=c.headers(ALICE, write=True)
        )
        assert made.status == 200, await made.text()
        assert (await c.client.get(admin_only, headers=c.headers(ALICE))).status == 200
        [(whom, text)] = told
        assert whom == "bob" and "Alice switched on administer" in text and "fix a trigger" in text

        c.world.clock.advance(timedelta(hours=4))
        assert (await c.client.get(admin_only, headers=c.headers(ALICE))).status == 403


async def test_ending_early_keeps_the_record(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.world.activations.enforced = True
        await c.client.post(
            "/api/me/activation", json=ACTIVATE, headers=c.headers(ALICE, write=True)
        )
        ended = await c.client.delete("/api/me/activation", headers=c.headers(ALICE, write=True))
        assert ended.status == 200
        [record] = c.world.right_activations.all()
        assert record.reason == "fix a trigger" and not record.active(c.world.clock.now())
        assert record.ends_at < record.starts_at + timedelta(hours=4)
        assert (await c.client.get("/api/allow-rules", headers=c.headers(ALICE))).status == 403


async def test_only_ones_own_powerful_rights_with_a_reason_and_a_set_length(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.world.activations.enforced = True
        bob = c.headers(BOB, write=True)
        assert (await c.client.post("/api/me/activation", json=ACTIVATE, headers=bob)).status == 400
        alice = c.headers(ALICE, write=True)
        for bad in ({"reason": "x"}, {"hours": 3}, {"permissions": []}):
            response = await c.client.post(
                "/api/me/activation", json={**ACTIVATE, **bad}, headers=alice
            )
            assert response.status == 400, bad
