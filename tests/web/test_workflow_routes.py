import asyncio

from aios.entities.users.permission import Permission
from aios.entities.workflows.run_status import RunStatus
from tests.web.console import ALICE, BOB, Console

FLOW = {
    "id": "greet",
    "description": "Says hello",
    "available_to": ["everyone"],
    "inputs": {"type": "object", "properties": {"name": {"type": "string"}}},
    "steps": [{"id": "hello", "agent": "orchestrator", "prompt": "Greet {{ inputs.name }}"}],
}


async def _create(c: Console, flow: dict | None = None, who: str = ALICE):  # type: ignore[no-untyped-def,type-arg]
    return await c.client.post(
        "/api/workflows", json={"workflow": flow or FLOW}, headers=c.headers(who, write=True)
    )


async def test_a_workflow_is_saved_checked_and_listed(tmp_path) -> None:
    async with Console(tmp_path) as c:
        assert (await _create(c)).status == 201
        assert c.workflows.get("greet") is not None
        assert (await _create(c)).status == 409
        broken = {**FLOW, "id": "broken", "steps": [{"id": "a", "agent": "nobody", "prompt": "x"}]}
        response = await _create(c, broken)
        assert response.status == 400 and "nobody" in await response.text()
        listed = await (await c.client.get("/api/workflows", headers=c.headers(ALICE))).json()
        assert [w["id"] for w in listed["workflows"]] == ["greet"]
        assert listed["may_edit"] and "agents" in listed["choices"]


async def test_yaml_is_read_and_checked_without_saving(tmp_path) -> None:
    async with Console(tmp_path) as c:
        text = "steps:\n  - id: a\n    approve: 'Go {{ inputs.x'\n"
        response = await c.client.post(
            "/api/workflows/check", json={"yaml": text}, headers=c.headers(ALICE, write=True)
        )
        body = await response.json()
        assert body["workflow"]["steps"][0]["approve"].startswith("Go")
        assert body["problems"] and c.workflows.all() == []


async def test_members_run_but_do_not_write_workflows(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _create(c)
        assert (await _create(c, {**FLOW, "id": "mine"}, BOB)).status == 403
        listed = await (await c.client.get("/api/workflows", headers=c.headers(BOB))).json()
        assert [w["id"] for w in listed["workflows"]] == ["greet"] and not listed["may_edit"]
        started = await c.client.post(
            "/api/workflows/greet/runs",
            json={"inputs": {"name": "Bo"}},
            headers=c.headers(BOB, write=True),
        )
        assert started.status == 201
        run_id = (await started.json())["run"]["id"]
        run = await c.workflow_runner.wait(run_id, 5)
        assert run.status is RunStatus.DONE, run.error
        # Runs are their user's: Alice sees it as an administrator, Bob his own.
        bobs = await (await c.client.get("/api/workflow-runs", headers=c.headers(BOB))).json()
        assert [r["id"] for r in bobs["runs"]] == [run_id]
        read = await c.client.get(f"/api/workflow-runs/{run_id}", headers=c.headers(BOB))
        assert (await read.json())["run"]["steps"]["hello"]["status"] == "done"


async def test_without_administer_a_workflow_reaches_only_your_own_groups(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_WORKFLOWS)
        own = await _create(c, {**FLOW, "id": "ours", "available_to": ["group:member"]}, BOB)
        assert own.status == 201
        other = await _create(c, {**FLOW, "id": "theirs", "available_to": ["group:owner"]}, BOB)
        assert other.status == 403


async def test_bad_inputs_are_refused_at_the_start(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _create(c)
        response = await c.client.post(
            "/api/workflows/greet/runs",
            json={"inputs": {"name": 3}},
            headers=c.headers(ALICE, write=True),
        )
        assert response.status == 400 and "inputs" in await response.text()
        await asyncio.sleep(0)


async def test_a_trigger_can_start_a_workflow(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _create(c)
        trigger = {"name": "t", "cron": ["0 7 * * *"], "user_id": "alice", "workflow": "greet"}
        h = c.headers(ALICE, write=True)
        response = await c.client.post("/api/triggers", json=trigger, headers=h)
        assert response.status == 201
        saved = c.triggers.get((await response.json())["name"])
        assert saved is not None and saved.workflow == "greet" and saved.prompt == ""
        trigger = {**trigger, "name": "t2"}
        wrong = {**trigger, "workflow": "missing"}
        assert (await c.client.post("/api/triggers", json=wrong, headers=h)).status == 400
        bad = {**trigger, "inputs": {"name": 1}}
        assert (await c.client.post("/api/triggers", json=bad, headers=h)).status == 400


async def test_the_check_names_the_step_a_problem_is_in(tmp_path) -> None:
    async with Console(tmp_path) as c:
        flow = {
            **FLOW,
            "steps": [
                {
                    "id": "a",
                    "if": "true",
                    "then": [{"id": "say", "send_message": {"to": "", "via": "x", "text": "t"}}],
                },
                {"id": "b", "agent": "orchestrator", "prompt": ""},
            ],
        }
        response = await c.client.post(
            "/api/workflows/check", json={"workflow": flow}, headers=c.headers(ALICE, write=True)
        )
        issues = (await response.json())["issues"]
        assert {"step": "say", "message": "send_message.to is empty"} in issues
        assert {"step": "b", "message": "an agent step needs a prompt"} in issues


async def test_positions_are_kept_only_for_steps_that_exist(tmp_path) -> None:
    async with Console(tmp_path) as c:
        flow = {**FLOW, "layout": {"hello": [10.04, 20], "gone": [1, 2]}}
        assert (await _create(c, flow)).status == 201
        assert c.workflows.get("greet").layout == {"hello": [10.0, 20.0]}  # type: ignore[union-attr]


async def test_unconnected_steps_are_kept_and_never_run(tmp_path) -> None:
    async with Console(tmp_path) as c:
        loose = [[{"id": "later", "agent": "orchestrator"}]]
        flow = {**FLOW, "unconnected": loose, "layout": {"later": [5, 5]}}
        assert (await _create(c, flow)).status == 201
        saved = c.workflows.get("greet")
        assert saved is not None and saved.unconnected == loose
        assert saved.layout == {"later": [5.0, 5.0]}
        assert [s.id for s in saved.walk()] == ["hello"]


async def test_a_step_is_tested_on_the_examples_and_its_answer_kept(tmp_path) -> None:
    async with Console(tmp_path) as c:
        h = c.headers(ALICE, write=True)
        put = await c.client.put(
            "/api/workflows/greet/samples/inputs", json={"inputs": {"name": "Bo"}}, headers=h
        )
        assert put.status == 200
        flow = {
            **FLOW,
            "steps": [
                *FLOW["steps"],
                {"id": "check", "if": "steps.hello.output == 'ok'"},
            ],
        }
        tested = await (
            await c.client.post(
                "/api/workflows/greet/test", json={"workflow": flow, "step": "hello"}, headers=h
            )
        ).json()
        assert tested == {"ok": True, "output": "ok"}
        prompt = c.world.engine.requests[-1].text  # type: ignore[attr-defined]
        assert "Greet Bo" in prompt
        # The next step is tested on what the first one answered.
        checked = await (
            await c.client.post(
                "/api/workflows/greet/test", json={"workflow": flow, "step": "check"}, headers=h
            )
        ).json()
        assert checked == {"ok": True, "output": True}
        samples = await (await c.client.get("/api/workflows/greet/samples", headers=h)).json()
        assert samples["inputs"] == {"name": "Bo"}
        assert samples["steps"]["hello"]["output"] == "ok"
        assert samples["steps"]["hello"]["source"] == "test"


async def test_a_failing_test_says_why(tmp_path) -> None:
    async with Console(tmp_path) as c:
        flow = {**FLOW, "steps": [{"id": "bad", "agent": "orchestrator", "prompt": "{{ nope.x }}"}]}
        result = await (
            await c.client.post(
                "/api/workflows/greet/test",
                json={"workflow": flow, "step": "bad"},
                headers=c.headers(ALICE, write=True),
            )
        ).json()
        assert result["ok"] is False and "nope" in result["error"]


async def test_a_manager_changes_only_workflows_within_their_reach(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_WORKFLOWS)
        admins_only = {**FLOW, "id": "admins", "available_to": []}
        assert (await _create(c, admins_only)).status == 201
        h = c.headers(BOB, write=True)
        # Alice runs it with her rights: Bob may not change or delete it.
        changed = await c.client.put("/api/workflows/admins", json={"workflow": FLOW}, headers=h)
        assert changed.status == 403
        assert (await c.client.delete("/api/workflows/admins", headers=h)).status == 403
        # Nor start it from one of his own.
        nested = {**FLOW, "id": "outer", "steps": [{"id": "w", "workflow": "admins"}]}
        assert (await _create(c, nested, BOB)).status == 403
        assert (await _create(c, {**FLOW, "id": "his"}, BOB)).status == 201


async def test_a_tested_step_s_answer_is_its_tester_s_own(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.grant("member", Permission.MANAGE_WORKFLOWS)
        alice = c.headers(ALICE, write=True)
        await c.client.put(
            "/api/workflows/greet/samples/inputs", json={"inputs": {"name": "Al"}}, headers=alice
        )
        tested = await c.client.post(
            "/api/workflows/greet/test", json={"workflow": FLOW, "step": "hello"}, headers=alice
        )
        assert (await tested.json())["ok"]
        bobs = await (
            await c.client.get("/api/workflows/greet/samples", headers=c.headers(BOB))
        ).json()
        assert bobs == {"inputs": {}, "steps": {}}
        alices = await (await c.client.get("/api/workflows/greet/samples", headers=alice)).json()
        assert alices["inputs"] == {"name": "Al"} and alices["steps"]["hello"]["output"] == "ok"
