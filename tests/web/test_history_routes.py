import pytest
from aiohttp import web

from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.agents.agent import Agent
from aios.entities.connectors.connector import Connector
from aios.web.routes.repository_routes import RepositoryRoutes
from tests.web.console import ALICE, BOB, Console


async def test_an_agent_has_a_history_and_an_old_version_comes_back(tmp_path) -> None:
    async with Console(tmp_path) as c:
        rw = c.repo_world
        CurrentAuthor.set(ChangeAuthor(name="Alice", email=ALICE))
        first = Agent(id="weather", description="Weather.", prompt="Say the weather.\n")
        await rw.agents.put(first)
        await rw.agents.put(first.model_copy(update={"prompt": "Broken prompt.\n"}))
        h = c.headers(ALICE, write=True)
        assert (
            await c.client.get("/api/history/agents/weather", headers=c.headers(BOB))
        ).status == 403
        data = await (await c.client.get("/api/history/agents/weather", headers=h)).json()
        newest, oldest = data["commits"]
        assert newest["author"] == "Alice" and data["path"] == "agents/weather.md"
        diff = await (
            await c.client.get(f"/api/history/agents/weather/{newest['commit']}", headers=h)
        ).json()
        assert "-Say the weather." in diff["diff"] and "+Broken prompt." in diff["diff"]
        r = await c.client.post(
            "/api/history/agents/weather/restore", json={"commit": oldest["commit"]}, headers=h
        )
        assert r.status == 200
        assert rw.agents.get("weather").prompt == "Say the weather.\n"  # type: ignore[union-attr]
        assert (
            len(
                (await (await c.client.get("/api/history/agents/weather", headers=h)).json())[
                    "commits"
                ]
            )
            == 3
        )


async def test_bad_names_and_commits_are_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        assert (await c.client.get("/api/history/users/x", headers=h)).status == 404
        assert (await c.client.get("/api/history/agents/..", headers=h)).status in (400, 404)
        bad = await c.client.get("/api/history/agents/weather/HEAD~1", headers=h)
        assert bad.status == 400
        missing = await c.client.post(
            "/api/history/agents/nope/restore", json={"commit": "abcdef1"}, headers=h
        )
        assert missing.status == 404


async def test_an_old_connector_with_a_secret_comes_back_without_it(tmp_path) -> None:
    async with Console(tmp_path) as c:
        rw = c.repo_world
        CurrentAuthor.set(ChangeAuthor(name="Alice", email=ALICE))
        # Written before saves moved secrets out, straight into the repository.
        old = Connector(
            id="gh",
            config={
                "type": "http",
                "url": "https://x",
                "headers": {"Authorization": "Bearer ghp_old"},
            },
        )
        await rw.connectors.put(old)
        await rw.connectors.put(
            old.model_copy(update={"config": {"type": "http", "url": "https://x"}})
        )
        h = c.headers(ALICE, write=True)
        commits = (await (await c.client.get("/api/history/connectors/gh", headers=h)).json())[
            "commits"
        ]
        r = await c.client.post(
            "/api/history/connectors/gh/restore", json={"commit": commits[-1]["commit"]}, headers=h
        )
        assert r.status == 200, await r.text()
        restored = rw.connectors.get("gh")
        assert restored is not None
        header = restored.config["headers"]["Authorization"]
        assert (
            header.startswith("${")
            and "ghp_old" not in (rw.root / "connectors" / "gh.yaml").read_text()
        )
        assert c.variable_resolver.value_of(header[2:-1]) == "Bearer ghp_old"


def test_the_file_editor_refuses_a_connector_with_a_secret_written_out() -> None:
    connector = (
        "config:\n  type: http\n  url: https://x\n  headers: {Authorization: Bearer ghp_x}\n"
    )
    with pytest.raises(web.HTTPBadRequest) as refused:
        RepositoryRoutes._refuse_secrets("connectors/gh.yaml", connector)
    assert "headers.Authorization" in refused.value.text
    webhook = "url: https://x\nheaders: {X-Api-Key: abc}\n"
    with pytest.raises(web.HTTPBadRequest):
        RepositoryRoutes._refuse_secrets("webhooks/alert.yaml", webhook)
    # A reference, another folder, or text that does not load is not refused here.
    RepositoryRoutes._refuse_secrets(
        "connectors/gh.yaml", connector.replace("Bearer ghp_x", "${GH}")
    )
    RepositoryRoutes._refuse_secrets("agents/gh.md", connector)
    RepositoryRoutes._refuse_secrets("connectors/gh.yaml", "config: [unclosed")
