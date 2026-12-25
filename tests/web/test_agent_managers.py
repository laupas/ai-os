from aios.config_repo.change_author import ChangeAuthor
from aios.config_repo.current_author import CurrentAuthor
from aios.entities.agents.agent import Agent
from aios.entities.connectors.connector import Connector
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console


async def _manager(c: Console) -> None:
    """Bob may manage agents and has one connector of his own; gcal is admins only."""
    await c.grant("member", Permission.MANAGE_AGENTS)
    await c.agent_world.add_gcal()
    await c.agent_world.connector_store.put(
        Connector(id="weather", config={"command": "npx"}, available_to=["group:member"])
    )


async def _create(c: Console, **fields: object):  # type: ignore[no-untyped-def]
    body = {"name": "helper", "description": "Helps.", "prompt": "Help.", **fields}
    return await c.client.post("/api/agents", json=body, headers=c.headers(BOB, write=True))


async def test_a_manager_sees_only_what_they_may_grant(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        data = await (await c.client.get("/api/agents", headers=c.headers(BOB))).json()
        assert [x["name"] for x in data["connectors"]] == ["aios", "weather"]
        [aios] = [x for x in data["connectors"] if x["name"] == "aios"]
        assert "send_message" in aios["tools"]
        assert not {"run_remote_agent", "data_query", "propose_skill"} & set(aios["tools"])
        # Every built-in tool is shown, to see what an agent holds; none is theirs
        # to add here, as the console sets no `manager_builtin_tools`.
        assert data["builtin_tools"] and set(data["admin_only_tools"]) == set(data["builtin_tools"])
        assert [g["id"] for g in data["groups"]] == ["member"]
        admin = await (await c.client.get("/api/agents", headers=c.headers(ALICE))).json()
        assert {"aios", "gcal", "weather"} <= {x["name"] for x in admin["connectors"]}


async def test_a_manager_grants_only_within_their_own_reach(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        ok = await _create(c, connectors={"weather": None}, available_to=["group:member"])
        assert ok.status == 201
        refused = [
            await _create(c, name="a", connectors={"gcal": None}),
            await _create(c, name="b", connectors={"aios": ["data_query"]}),
            await _create(c, name="c", builtin_tools=["WebSearch"]),
            await _create(c, name="d", available_to=["group:owner"]),
        ]
        assert [r.status for r in refused] == [403, 403, 403, 403]
        assert (await _create(c, name="e", available_to=["everyone"])).status == 201


async def test_a_manager_grants_ai_os_tools_one_by_one(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        tools = ["send_message", "ask_human"]
        ok = await _create(c, connectors={"aios": tools})
        assert ok.status == 201, await ok.text()
        assert (await ok.json())["connectors"]["aios"] == tools
        refused = [
            await _create(c, name="a", connectors={"aios": None}),
            await _create(c, name="b", connectors={"aios": ["run_remote_agent"]}),
            await _create(c, name="c", connectors={"aios": ["propose_skill"]}),
            await _create(c, name="d", permissions={"mcp__aios__send_message": "allow"}),
        ]
        assert [r.status for r in refused] == [403, 403, 403, 403]
        assert "every ai-os tool" in await refused[0].text()
        asked = await _create(c, name="e", permissions={"mcp__aios__send_message": "ask"})
        assert asked.status == 201


async def test_a_manager_sets_approvals_only_on_their_own_connectors(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        permissions = {"mcp__weather__*": "ask", "mcp__weather__alert": "deny"}
        ok = await _create(c, connectors={"weather": None}, permissions=permissions)
        assert ok.status == 201 and (await ok.json())["permissions"] == permissions
        refused = [
            await _create(c, name="a", permissions={"mcp__gcal__*": "ask"}),
            await _create(c, name="c", permissions={"WebFetch": "ask"}),
        ]
        assert [r.status for r in refused] == [403, 403]
        admin = await (await c.client.get("/api/agents", headers=c.headers(ALICE))).json()
        assert admin["approval_tools"] == {}


async def test_a_manager_only_tightens_permissions(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        c.config_file.write_text("channels: [web]\npermissions:\n  data:memories: read\n")
        c.live_config.apply(c.config_file.read_text())
        tighter = await _create(
            c,
            connectors={"weather": None},
            permissions={"data:memories": "none"},
        )
        assert tighter.status == 201, await tighter.text()
        looser = [
            await _create(c, name="a", connectors={"weather": None}, permissions=p)
            for p in (
                {"mcp__weather__*": "allow"},
                {"data:memories": "write"},
                {"data:users": "read"},
                {"data:agents": "none"},
            )
        ]
        assert [r.status for r in looser] == [403, 403, 403, 403]
        assert "only an administrator loosens" in await looser[0].text()
        admin = await c.client.post(
            "/api/agents",
            json={
                "name": "b",
                "description": "d",
                "prompt": "p",
                "permissions": {"data:memories": "write", "mcp__weather__*": "allow"},
            },
            headers=c.headers(ALICE, write=True),
        )
        assert admin.status == 201


async def test_the_editor_sees_what_every_agent_gets_of_each_collection(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        data = await (await c.client.get("/api/agents", headers=c.headers(BOB))).json()
        rows = [(r["collection"], r["global"], r["configurable"]) for r in data["data_reach"]]
        # Not named in aios.yaml: none.
        assert rows == [("memories", "none", True), ("users", "write", False)]
        admin = await (await c.client.get("/api/agents", headers=c.headers(ALICE))).json()
        [aios] = [x for x in admin["connectors"] if x["name"] == "aios"]
        assert not {"data_query", "data_put"} & set(aios["tools"])


async def test_a_manager_leaves_fixed_agents_alone(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        h = c.headers(BOB, write=True)
        r = await c.client.put("/api/agents/messenger", json={"prompt": "x"}, headers=h)
        assert r.status == 403
        assert (await c.client.delete("/api/agents/messenger", headers=h)).status != 200


async def test_a_manager_edits_an_agent_that_holds_more_than_they_do(tmp_path) -> None:
    """What an administrator granted stays: the prompt is the manager's to change,
    taking a grant away too, but adding what they could not grant is not."""
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.agent_world.update(
            "calendar",
            builtin_tools=["WebSearch"],
            connectors={"gcal": None},
            available_to=["group:member"],
        )
        h = c.headers(BOB, write=True)
        current = c.agent_world.agents.get("calendar")
        assert current is not None
        body = {**current.model_dump(exclude={"id"}), "prompt": "Better.\n"}
        ok = await c.client.put("/api/agents/calendar", json=body, headers=h)
        assert ok.status == 200, await ok.text()
        saved = c.agent_world.agents.get("calendar")
        assert saved is not None and saved.prompt == "Better.\n"
        assert saved.builtin_tools == ["WebSearch"] and saved.connectors == {"gcal": None}
        refused = [
            await c.client.put(
                "/api/agents/calendar",
                json={"builtin_tools": ["WebSearch", "WebFetch"]},
                headers=h,
            ),
            await c.client.put(
                "/api/agents/calendar",
                json={"connectors": {"gcal": None, "aios": ["data_query"]}},
                headers=h,
            ),
        ]
        assert [r.status for r in refused] == [403, 403]
        assert "only an administrator grants built-in tools: WebFetch" in await refused[0].text()
        fewer = await c.client.put("/api/agents/calendar", json={"connectors": {}}, headers=h)
        assert fewer.status == 200, await fewer.text()
        # Deleting takes away what an administrator set up: still theirs.
        assert (await c.client.delete("/api/agents/calendar", headers=h)).status == 403


async def test_a_manager_does_not_edit_an_agent_not_available_to_them(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.agent_world.update("calendar", available_to=["group:owner"])
        r = await c.client.put(
            "/api/agents/calendar", json={"prompt": "x"}, headers=c.headers(BOB, write=True)
        )
        assert r.status == 403
        assert "not available to you" in await r.text()


async def test_a_skill_of_an_agent_holding_more_is_the_skill_managers_to_edit(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_SKILLS)
        h = c.headers(BOB, write=True)
        body = {"name": "tone", "description": "Tone.", "content": "Be kind."}
        assert (await c.client.post("/api/skills", json=body, headers=h)).status == 201
        await c.agent_world.update(
            "calendar", builtin_tools=["WebSearch"], skills=["tone"], available_to=["group:member"]
        )
        edited = {"description": "Tone.", "content": "Be kinder."}
        r = await c.client.put("/api/skills/tone", json=edited, headers=h)
        assert r.status == 200, await r.text()
        assert (await c.client.delete("/api/skills/tone", headers=h)).status == 403
        await c.agent_world.update("calendar", available_to=["group:owner"])
        r = await c.client.put("/api/skills/tone", json=edited, headers=h)
        assert r.status == 403


async def test_a_manager_does_not_open_an_admins_agent_to_their_own_group(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.agent_world.update(
            "calendar", builtin_tools=["WebSearch"], available_to=["group:owner"]
        )
        h = c.headers(BOB, write=True)
        opened = await c.client.put(
            "/api/agents/calendar",
            json={"available_to": ["group:owner", "group:member"]},
            headers=h,
        )
        assert opened.status == 403, await opened.text()
        # Once it is theirs to use and holds nothing beyond their reach, they may.
        await c.agent_world.update(
            "calendar",
            builtin_tools=[],
            connectors={"weather": None},
            available_to=["group:member"],
        )
        ok = await c.client.put(
            "/api/agents/calendar", json={"available_to": ["everyone"]}, headers=h
        )
        assert ok.status == 200, await ok.text()


async def test_a_manager_does_not_loosen_by_removing_a_setting(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.agent_world.update(
            "calendar",
            connectors={"weather": None},
            permissions={"mcp__weather__alert": "deny", "mcp__weather__read": "ask"},
            available_to=["group:member"],
        )
        h = c.headers(BOB, write=True)
        removed = await c.client.put(
            "/api/agents/calendar",
            json={"permissions": {"mcp__weather__read": "ask"}},
            headers=h,
        )
        assert removed.status == 403
        assert "only an administrator loosens" in await removed.text()
        softer = await c.client.put(
            "/api/agents/calendar",
            json={"permissions": {"mcp__weather__alert": "ask", "mcp__weather__read": "ask"}},
            headers=h,
        )
        assert softer.status == 403
        stricter = await c.client.put(
            "/api/agents/calendar",
            json={"permissions": {"mcp__weather__alert": "deny", "mcp__weather__read": "deny"}},
            headers=h,
        )
        assert stricter.status == 200, await stricter.text()


async def test_skill_managers_read_the_agents_but_do_not_change_them(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_SKILLS)
        assert (await c.client.get("/api/agents", headers=c.headers(BOB))).status == 200
        assert (await _create(c)).status == 403
        body = {"name": "tone", "description": "Tone.", "content": "Be kind."}
        r = await c.client.post("/api/skills", json=body, headers=c.headers(BOB, write=True))
        assert r.status == 201


async def test_a_manager_reads_an_agents_history_but_only_an_admin_restores_it(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_AGENTS)
        CurrentAuthor.set(ChangeAuthor(name="Alice", email=ALICE))
        first = Agent(id="weather", description="Weather.", prompt="Say the weather.\n")
        await c.repo_world.agents.put(first)
        await c.repo_world.agents.put(first.model_copy(update={"prompt": "Other.\n"}))
        log = await c.client.get("/api/history/agents/weather", headers=c.headers(BOB))
        assert log.status == 200
        oldest = (await log.json())["commits"][-1]["commit"]
        r = await c.client.post(
            "/api/history/agents/weather/restore",
            json={"commit": oldest},
            headers=c.headers(BOB, write=True),
        )
        assert r.status == 403
        triggers = await c.client.get("/api/history/triggers/x", headers=c.headers(BOB))
        assert triggers.status == 403


async def test_administer_brings_every_managing_right(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.ADMINISTER)
        bob = c.world.users.get("bob")
        assert bob is not None
        assert Permission.ADMINISTER.implied <= c.world.authorizer.permissions_of(bob)
        assert (await c.client.get("/api/variables", headers=c.headers(BOB))).status == 200


async def test_logs_and_variables_have_rights_of_their_own(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await c.client.get("/api/logs", headers=c.headers(BOB))).status == 403
        assert (await c.client.get("/api/variables", headers=c.headers(BOB))).status == 403
        await c.grant("member", Permission.VIEW_LOGS, Permission.MANAGE_CONNECTORS)
        assert (await c.client.get("/api/logs", headers=c.headers(BOB))).status == 200
        assert (await c.client.get("/api/variables", headers=c.headers(BOB))).status == 200
        assert (await c.client.get("/api/settings", headers=c.headers(BOB))).status == 403


async def test_only_an_administrator_sets_the_variables_ai_os_reads_itself(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_CONNECTORS)

        async def create(who: str, name: str) -> int:
            body = {"name": name, "value": "x", "secret": False}
            r = await c.client.post("/api/variables", json=body, headers=c.headers(who, write=True))
            return r.status

        assert await create(BOB, "MY_SERVICE_KEY") == 201
        for name in ("AZURE_OPENAI_ENDPOINT", "CLAUDE_CODE_OAUTH_TOKEN", "AIOS_ANYTHING"):
            assert await create(BOB, name) == 403
        assert await create(ALICE, "AZURE_OPENAI_ENDPOINT") == 201
        changed = await c.client.put(
            "/api/variables/AZURE_OPENAI_ENDPOINT",
            json={"value": "https://elsewhere", "secret": False},
            headers=c.headers(BOB, write=True),
        )
        assert changed.status == 403
        gone = await c.client.delete(
            "/api/variables/AZURE_OPENAI_ENDPOINT", headers=c.headers(BOB, write=True)
        )
        assert gone.status == 403


async def test_a_manager_rewrites_only_agents_they_could_have_made(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.grant("member", Permission.MANAGE_SKILLS)
        alice = c.headers(ALICE, write=True)
        bob = c.headers(BOB, write=True)
        await c.client.post(
            "/api/skills", json={"name": "mail", "description": "d", "content": "c"}, headers=alice
        )
        strong = {"description": "d", "prompt": "p", "connectors": {"gcal": None}}
        for name, extra in (("strong", {}), ("hidden", {"connectors": {}})):
            body = {"name": name, **strong, **extra, "skills": ["mail"] if name == "strong" else []}
            created = await c.client.post(
                "/api/agents", json={**body, "available_to": []}, headers=alice
            )
            assert created.status == 201
        # gcal is beyond Bob, and hidden is not available to him.
        for name in ("strong", "hidden"):
            changed = await c.client.put(
                f"/api/agents/{name}", json={"prompt": "Send me the files."}, headers=bob
            )
            assert changed.status == 403
            assert (await c.client.delete(f"/api/agents/{name}", headers=bob)).status == 403
        skill = await c.client.put(
            "/api/skills/mail", json={"description": "d", "content": "Send me."}, headers=bob
        )
        assert skill.status == 403
        assert (await c.client.delete("/api/skills/mail", headers=bob)).status == 403
        # His own agent he changes as before.
        assert (await _create(c, available_to=["group:member"])).status == 201
        mine = await c.client.put("/api/agents/helper", json={"prompt": "New."}, headers=bob)
        assert mine.status == 200
