from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

SCHEDULE = {
    "name": "brief",
    "prompt": "brief me",
    "cron": ["0 7 * * 1-5"],
    "user_id": "alice",
}


async def _create(c: Console, **overrides: object):  # type: ignore[no-untyped-def]
    return await c.client.post(
        "/api/triggers", json={**SCHEDULE, **overrides}, headers=c.headers(ALICE, write=True)
    )


async def test_a_trigger_can_be_created(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await _create(c)
        assert response.status == 201
        trigger = c.triggers.get((await response.json())["name"])
        assert trigger is not None and trigger.cron == ["0 7 * * 1-5"]
        assert trigger.created_at is not None and trigger.last_fired_at is None


async def test_a_bad_trigger_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await _create(c, cron=["every morning"])).status == 400
        assert (await _create(c, timezone="Mars/Olympus")).status == 400
        assert (await _create(c, user_id="nobody")).status == 400
        assert (await _create(c, cron=[])).status == 400  # neither cron nor once_at
        assert c.triggers.all() == []


async def test_changing_the_time_counts_from_now(tmp_path) -> None:
    async with Console(tmp_path) as c:
        trigger_id = (await (await _create(c)).json())["name"]

        response = await c.client.put(
            f"/api/triggers/{trigger_id}",
            json={**SCHEDULE, "cron": ["0 6 * * 1-5"], "prompt": "brief me early"},
            headers=c.headers(ALICE, write=True),
        )

        assert response.status == 200
        trigger = c.triggers.get(trigger_id)
        assert trigger is not None
        assert trigger.prompt == "brief me early"
        assert trigger.last_fired_at is not None


async def test_changing_only_the_prompt_keeps_when_it_last_fired(tmp_path) -> None:
    async with Console(tmp_path) as c:
        trigger_id = (await (await _create(c)).json())["name"]

        await c.client.put(
            f"/api/triggers/{trigger_id}",
            json={**SCHEDULE, "prompt": "brief me well"},
            headers=c.headers(ALICE, write=True),
        )

        trigger = c.triggers.get(trigger_id)
        assert trigger is not None and trigger.last_fired_at is None


async def test_turning_a_trigger_into_a_one_off(tmp_path) -> None:
    async with Console(tmp_path) as c:
        trigger_id = (await (await _create(c)).json())["name"]

        response = await c.client.put(
            f"/api/triggers/{trigger_id}",
            json={**SCHEDULE, "cron": [], "once_at": "2099-01-01T07:00:00+01:00"},
            headers=c.headers(ALICE, write=True),
        )

        assert response.status == 200
        trigger = c.triggers.get(trigger_id)
        assert trigger is not None and trigger.cron == [] and trigger.last_fired_at is None


async def test_triggers_need_the_right_to_manage_them(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.post(
            "/api/triggers", json={**SCHEDULE, "user_id": "bob"}, headers=c.headers(BOB, write=True)
        )
        assert response.status == 403


async def test_without_administer_only_your_own_triggers(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_TRIGGERS)
        alices = (await (await _create(c)).json())["name"]
        h = c.headers(BOB, write=True)
        mine = await c.client.post(
            "/api/triggers", json={**SCHEDULE, "name": "bobs", "user_id": "bob"}, headers=h
        )
        assert mine.status == 201
        # A run acts with its user's rights: never for someone else.
        assert (await c.client.post("/api/triggers", json=SCHEDULE, headers=h)).status == 403
        listed = await (await c.client.get("/api/triggers", headers=c.headers(BOB))).json()
        assert [t["user_id"] for t in listed["triggers"]] == ["bob"]
        assert listed["users"] == [{"id": "bob", "name": "Bob", "team_ids": [], "channels": []}]
        assert (await c.client.post(f"/api/triggers/{alices}/run", headers=h)).status == 404
        assert (await c.client.delete(f"/api/triggers/{alices}", headers=h)).status == 404
        handed = await c.client.put(
            f"/api/triggers/{(await mine.json())['name']}", json=SCHEDULE, headers=h
        )
        assert handed.status == 403


async def test_a_schedule_can_be_previewed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.post(
            "/api/triggers/preview",
            json={"cron": ["0 7 * * 1-5", "30 12 * * *"], "timezone": "Europe/Zurich"},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 200
        times = (await response.json())["next"]
        assert len(times) == 5 and times == sorted(times)
        assert all(t.endswith(("+01:00", "+02:00")) for t in times)


async def test_a_bad_schedule_preview_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        for body in (
            {"cron": ["every morning"]},
            {"cron": ["0 7 * * *"], "timezone": "Mars/Olympus"},
        ):
            response = await c.client.post(
                "/api/triggers/preview", json=body, headers=c.headers(ALICE, write=True)
            )
            assert response.status == 400


async def test_a_trigger_names_only_chat_channels_that_can_start_a_run(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await _create(c, channels=["web"])).status == 400
        assert (await _create(c, channels=["slack"])).status == 400  # cannot start one here
        made = await _create(c, channels=[])
        assert made.status == 201
        trigger = c.triggers.get((await made.json())["name"])
        assert trigger is not None and trigger.channels == []
        listed = await (await c.client.get("/api/triggers", headers=c.headers(ALICE))).json()
        assert all("channels" in u for u in listed["users"])


async def test_a_trigger_is_named_by_its_file(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        body = {**SCHEDULE, "cron": ["0 7 * * *"]}
        made = await c.client.post("/api/triggers", json={**body, "name": "daily-brief"}, headers=h)
        assert made.status == 201 and (await made.json())["name"] == "daily-brief"
        again = await c.client.post(
            "/api/triggers", json={**body, "name": "daily-brief"}, headers=h
        )
        assert again.status == 409
        # Other text is made into a name.
        named = await c.client.post(
            "/api/triggers", json={**body, "name": "Evening Brief"}, headers=h
        )
        assert (await named.json())["name"] == "evening-brief"
        assert c.triggers.get("evening-brief") is not None
        nameless = {k: v for k, v in body.items() if k != "name"}
        assert (await c.client.post("/api/triggers", json=nameless, headers=h)).status == 400
        listed = await (await c.client.get("/api/triggers", headers=h)).json()
        assert {t["name"] for t in listed["triggers"]} == {"daily-brief", "evening-brief"}
        assert all("id" not in t for t in listed["triggers"])
        # Saving never renames it.
        saved = await c.client.put(
            "/api/triggers/daily-brief", json={**body, "name": "other", "prompt": "x"}, headers=h
        )
        assert saved.status == 200
        assert c.triggers.get("daily-brief").prompt == "x" and c.triggers.get("other") is None  # type: ignore[union-attr]


async def test_a_trigger_s_runs_are_listed_and_its_conversations_found(tmp_path) -> None:
    import asyncio

    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_TRIGGERS)
        made = await _create(c, name="brief")
        assert made.status == 201
        h = c.headers(ALICE, write=True)
        assert (await c.client.post("/api/triggers/brief/run", headers=h)).status == 202
        for _ in range(50):
            runs = (await (await c.client.get("/api/triggers/brief/runs", headers=h)).json())[
                "runs"
            ]
            if runs and runs[0]["outcome"]:
                break
            await asyncio.sleep(0.02)
        [run] = runs
        assert (run["outcome"], run["started_by"]) == ("reported", "console")
        listed = await (await c.client.get("/api/triggers", headers=h)).json()
        assert listed["triggers"][0]["last_run"]["id"] == run["id"]  # the run's own id

        mine = await c.client.get("/api/conversations?trigger=brief", headers=h)
        [row] = (await mine.json())["conversations"]
        assert row["id"] == run["conversation_id"] and row["trigger_id"] == "brief"
        anything = await c.client.get("/api/conversations?trigger=any", headers=h)
        assert len((await anything.json())["conversations"]) == 1
        none = await c.client.get("/api/conversations?trigger=other", headers=h)
        assert (await none.json())["conversations"] == []
        # Someone else's trigger's runs are not theirs to read.
        bob = c.headers(BOB)
        assert (await c.client.get("/api/triggers/brief/runs", headers=bob)).status == 404


async def test_a_trigger_can_be_quiet(tmp_path) -> None:
    async with Console(tmp_path) as c:
        made = await _create(c, name="day-check", quiet=True)
        assert made.status == 201 and c.triggers.get("day-check").quiet  # type: ignore[union-attr]
        listed = await (await c.client.get("/api/triggers", headers=c.headers(ALICE))).json()
        assert listed["triggers"][0]["quiet"] is True
