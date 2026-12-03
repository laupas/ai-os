from datetime import timedelta

from tests.store.store_source_world import commit_change
from tests.store.test_store_routes import _install, _with_source
from tests.web.console import ALICE, BOB, Console


async def _settings(c: Console, **value: object) -> None:
    response = await c.client.put(
        "/api/settings/sections/store_updates",
        json={"value": value},
        headers=c.headers(ALICE, write=True),
    )
    assert response.status == 200, await response.text()


async def _with_versioned_hello(c: Console, tmp_path) -> str:
    """The source's code connector, given a version so it can have an update."""
    url = await _with_source(c, tmp_path)
    versioned = "Hello\nstore: {version: '1.0.0'}\n"
    commit_change(tmp_path / "source", "connectors/hello.yaml", "Hello\n", versioned)
    await c.client.post("/api/store/refresh", headers=c.headers(ALICE, write=True))
    return url


async def test_a_new_version_is_told_once_until_a_newer_one_comes(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_source(c, tmp_path)
        assert (await _install(c, url, "agent", "cal")).status == 200
        source = tmp_path / "source"

        outcome = await c.store_watch.check_now()
        assert outcome.available == {} and c.store_notices.sent == []

        commit_change(source, "agents/cal.md", "'1.0.0'", "'1.2.0'")
        outcome = await c.store_watch.check_now()
        assert outcome.available == {"agent:cal": "1.2.0"}
        assert len(c.store_notices.sent) == 1 and "agent:cal → 1.2.0" in c.store_notices.sent[0]
        assert c.agent_world.agents.get("cal") is not None  # notify installs nothing

        await c.store_watch.check_now()
        assert len(c.store_notices.sent) == 1  # still pending, not told again

        commit_change(source, "agents/cal.md", "'1.2.0'", "'1.3.0'")
        await c.store_watch.check_now()
        assert len(c.store_notices.sent) == 2 and "1.3.0" in c.store_notices.sent[1]


async def test_update_mode_installs_and_says_what_it_installed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_source(c, tmp_path)
        assert (await _install(c, url, "agent", "cal")).status == 200
        await _settings(c, mode="update")
        source = tmp_path / "source"
        commit_change(source, "agents/cal.md", "You manage the calendar.", "You run the calendar.")
        commit_change(source, "agents/cal.md", "'1.0.0'", "'1.1.0'")

        outcome = await c.store_watch.check_now()

        assert outcome.updated == {"agent:cal": "1.1.0"} and outcome.available == {}
        assert "You run the calendar." in c.agent_world.agents.get("cal").prompt
        records = (c.repo_world.root / ".aios-store.yaml").read_text()
        assert "version: 1.1.0" in records and "installed_by: ai-os" in records
        assert "updated automatically" in c.store_notices.sent[0]
        await c.store_watch.check_now()
        assert len(c.store_notices.sent) == 1  # nothing left to tell


async def test_a_code_connector_is_updated_only_when_code_is_included(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_versioned_hello(c, tmp_path)
        assert (await _install(c, url, "connector", "hello", trust_code=True)).status == 200
        commit_change(tmp_path / "source", "connectors/hello.yaml", "'1.0.0'", "'1.1.0'")
        await _settings(c, mode="update")

        outcome = await c.store_watch.check_now()
        assert outcome.updated == {} and "code connector" in outcome.skipped["connector:hello"]
        assert "not updated automatically" in c.store_notices.sent[0]

        await _settings(c, mode="update", include_code=True)
        outcome = await c.store_watch.check_now()
        assert outcome.updated == {"connector:hello": "1.1.0"}


async def test_an_update_that_needs_a_value_nobody_gave_is_left_for_a_person(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_source(c, tmp_path)
        source = tmp_path / "source"
        commit_change(source, "connectors/gcal.yaml", "store:\n", "store:\n  version: '1.0.0'\n")
        await c.client.post("/api/store/refresh", headers=c.headers(ALICE, write=True))
        values = {"GCAL_ID": "client-1", "GCAL_SECRET": "s3cret"}
        assert (await _install(c, url, "connector", "gcal", variables=values)).status == 200
        commit_change(
            source,
            "connectors/gcal.yaml",
            "  version: '1.0.0'\n",
            "  version: '2.0.0'\n",
        )
        commit_change(
            source,
            "connectors/gcal.yaml",
            "    - {variable: GCAL_SECRET, label: Client secret}\n",
            "    - {variable: GCAL_SECRET, label: Client secret}\n"
            "    - {variable: GCAL_TENANT, label: Tenant}\n",
        )
        await _settings(c, mode="update")

        outcome = await c.store_watch.check_now()

        assert outcome.skipped == {"connector:gcal": "needs a value for GCAL_TENANT"}


async def test_it_runs_on_its_cron_slot_and_only_while_switched_on(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_source(c, tmp_path)
        assert (await _install(c, url, "agent", "cal")).status == 200
        commit_change(tmp_path / "source", "agents/cal.md", "'1.0.0'", "'1.2.0'")
        clock = c.world.clock

        await c.store_watch.tick()  # off by default
        assert c.store_watch.status()["last_run_at"] is None

        await _settings(c, enabled=True, cron=["0 * * * *"])
        await c.store_watch.tick()  # switched on: waits for the next slot
        assert c.store_notices.sent == []
        assert c.store_watch.status()["next_run_at"] is not None

        clock.advance(timedelta(hours=1))
        await c.store_watch.tick()
        assert len(c.store_notices.sent) == 1
        await c.store_watch.tick()  # the same slot does not run twice
        assert c.store_watch.status()["last"]["available"] == {"agent:cal": "1.2.0"}

        await _settings(c, enabled=False)
        await c.store_watch.tick()
        assert c.store_watch.status()["last_run_at"] is None


async def test_a_bad_cron_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.put(
            "/api/settings/sections/store_updates",
            json={"value": {"cron": ["every day"]}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 400


async def test_the_status_and_check_now_are_for_administrators(tmp_path) -> None:
    async with Console(tmp_path) as c:
        url = await _with_source(c, tmp_path)
        assert (await _install(c, url, "agent", "cal")).status == 200
        commit_change(tmp_path / "source", "agents/cal.md", "'1.0.0'", "'1.2.0'")
        assert (await c.client.get("/api/store/updates", headers=c.headers(BOB))).status == 403
        check = "/api/store/updates/check"
        assert (await c.client.post(check, headers=c.headers(BOB, write=True))).status == 403

        response = await c.client.post(check, headers=c.headers(ALICE, write=True))

        assert response.status == 200, await response.text()
        status = await response.json()
        assert (status["enabled"], status["mode"]) == (False, "notify")
        assert status["last"]["available"] == {"agent:cal": "1.2.0"}
