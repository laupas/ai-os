import asyncio

from aios.approvals.config_change_checks import ConfigChangeChecks
from aios.entities.agents.agent import Agent
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.connectors.connector import Connector
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.permission import Permission
from tests.web.console import ALICE, BOB, Console

HELPER = {
    "id": "helper",
    "description": "Helps.",
    "prompt": "Help.",
    "connectors": {"weather": None},
    "available_to": ["group:member"],
}


async def _manager(c: Console) -> None:
    """Bob (group member) may manage agents and has the weather connector; gcal is
    for administrators only. `helper` is available to his group."""
    await c.grant("member", Permission.MANAGE_AGENTS)
    await c.agent_world.add_gcal()
    await c.agent_world.connector_store.put(
        Connector(id="weather", config={"command": "npx"}, available_to=["group:member"])
    )
    await c.agent_world.agents.save(Agent.model_validate(HELPER))


async def _ask(c: Console, change: ApprovalChange) -> tuple[asyncio.Task, str]:
    """The configurator asking, as `ConfigChangeApprovalRule` does."""
    binding = ChannelBinding(channel="web", address=ALICE, thread="t")
    conversation = await c.world.resolver.resolve(binding, c.world.alice)
    asking = asyncio.create_task(
        c.world.approval_service.request(
            conversation.id,
            binding,
            f"{change.action} {change.name}?",
            ["Yes", "No"],
            Permission.ADMINISTER,
            change=change,
        )
    )
    await asyncio.sleep(0.05)
    [approval] = [a for a in c.world.approvals.all() if a.change == change]
    return asking, approval.id


def _save(**fields: object) -> ApprovalChange:
    return ApprovalChange(
        kind="agents", name="helper", action="save", document={**HELPER, **fields}
    )


async def _answer(c: Console, who: str, approval_id: str) -> int:
    response = await c.client.post(
        f"/api/approvals/{approval_id}", json={"answer": "Yes"}, headers=c.headers(who, write=True)
    )
    return response.status


async def _listed(c: Console, who: str) -> list[str]:
    response = await c.client.get("/api/approvals", headers=c.headers(who))
    return [a["id"] for a in (await response.json())["approvals"]]


async def test_a_manager_approves_a_change_they_could_make_themselves(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        asking, approval_id = await _ask(c, _save(prompt="Help more."))
        assert await _listed(c, BOB) == [approval_id]
        assert await _answer(c, BOB, approval_id) == 200
        assert await asking == "Yes"


async def test_a_manager_may_not_approve_what_they_could_not_grant(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        refused = [
            _save(connectors={"weather": None, "gcal": None}),
            _save(builtin_tools=["WebSearch"]),
            _save(available_to=["group:owner"]),
            _save(permissions={"mcp__weather__*": "allow"}),
        ]
        for change in refused:
            asking, approval_id = await _ask(c, change)
            assert approval_id not in await _listed(c, BOB)
            assert await _answer(c, BOB, approval_id) == 409
            assert not asking.done()
            assert await _answer(c, ALICE, approval_id) == 200
            assert await asking == "Yes"


async def test_an_agent_not_available_to_the_manager_stays_with_administrators(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        await c.agent_world.agents.save(
            Agent.model_validate({**HELPER, "available_to": ["group:owner"]})
        )
        asking, approval_id = await _ask(c, _save(available_to=["group:owner"]))
        assert await _answer(c, BOB, approval_id) == 409
        asking.cancel()


async def test_a_manager_approves_deleting_an_agent_they_may_change(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        delete = ApprovalChange(kind="agents", name="helper", action="delete")
        asking, approval_id = await _ask(c, delete)
        assert await _answer(c, BOB, approval_id) == 200
        assert await asking == "Yes"


async def test_without_manage_agents_or_for_other_kinds_nothing_changes(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await c.agent_world.connector_store.put(
            Connector(id="weather", config={"command": "npx"}, available_to=["group:member"])
        )
        await c.agent_world.agents.save(Agent.model_validate(HELPER))
        asking, approval_id = await _ask(c, _save(prompt="Help more."))
        assert await _answer(c, BOB, approval_id) == 409
        await c.grant("member", Permission.MANAGE_AGENTS)
        skill = ApprovalChange(
            kind="skills",
            name="message-style",
            action="save",
            document={"id": "message-style", "description": "Voice.", "content": "x"},
        )
        skill_asking, skill_id = await _ask(c, skill)
        assert await _answer(c, BOB, skill_id) == 409
        assert await _answer(c, BOB, approval_id) == 200
        assert await asking == "Yes"
        skill_asking.cancel()


def _approver(c: Console) -> ConfigChangeChecks:
    """What the configurator asks before it asks anyone: could whoever asked approve it?"""
    return c.config_checks


async def test_the_configurator_learns_why_only_an_administrator_may_approve(tmp_path) -> None:
    async with Console(tmp_path) as c:
        await _manager(c)
        approver = _approver(c)
        bob, alice = c.world.users.get("bob"), c.world.users.get("alice")
        assert bob is not None and alice is not None
        assert approver.why_administrator(bob, _save(prompt="Help more.")) is None
        widened = approver.why_administrator(bob, _save(available_to=["group:owner"]))
        assert widened is not None and "group:owner" in widened
        assert approver.why_administrator(alice, _save(available_to=["group:owner"])) is None
        skill = ApprovalChange(kind="skills", name="s", action="delete")
        assert "skills" in (approver.why_administrator(bob, skill) or "")


async def test_an_agent_an_administrator_gave_more_keeps_it_when_a_manager_edits(tmp_path) -> None:
    """Untouched lines stay: the agent holds an ai-os tool that only an administrator
    grants (`run_remote_agent` goes with delegation), and a new prompt is the
    manager's to approve. Adding such a tool is not."""
    async with Console(tmp_path) as c:
        await _manager(c)
        granted = {"weather": None, "aios": ["run_remote_agent"]}
        await c.agent_world.agents.save(Agent.model_validate({**HELPER, "connectors": granted}))
        bob = c.world.users.get("bob")
        assert bob is not None
        checks = _approver(c)
        assert checks.why_administrator(bob, _save(connectors=granted, prompt="More.")) is None
        more = {**granted, "aios": ["run_remote_agent", "data_query"]}
        reason = checks.why_administrator(bob, _save(connectors=more))
        assert reason is not None and "data_query" in reason
        delete = ApprovalChange(kind="agents", name="helper", action="delete")
        reason = checks.why_administrator(bob, delete)
        assert reason is not None and "run_remote_agent" in reason


async def test_without_manage_agents_the_reason_is_the_right(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.world.users.get("bob")
        assert bob is not None
        reason = _approver(c).why_administrator(bob, _save(prompt="Help more."))
        assert reason is not None and "manage agents" in reason
