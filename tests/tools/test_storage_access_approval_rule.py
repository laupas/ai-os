from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.data_access import DataAccess
from aios.entities.users.user import User
from tests.tools.storage_tool_world import StorageToolWorld


def call(
    user: User,
    tool: str = "file_read",
    storage: str = "team",
    agent: str | None = "writer",
    cid: str = "c1",
    **extra: str,
) -> ToolCall:
    return ToolCall(
        tool_name=f"mcp__aios__{tool}",
        tool_input={"storage": storage, "path": "a.md", **extra},
        user=user,
        conversation_id=cid,
        agent=agent,
    )


async def world(tmp_path) -> StorageToolWorld:
    t = await StorageToolWorld(tmp_path).setup()
    await t.storages.storage(
        "team",
        available_to=["everyone"],
        writers=["everyone"],
        agents={"writer": DataAccess.WRITE, "asker": DataAccess.ASK, "reader": DataAccess.READ},
    )
    # Everyone reads it, only administrators change it.
    await t.storages.storage(
        "published", available_to=["everyone"], writers=None, agents={"writer": DataAccess.WRITE}
    )
    await t.storages.storage("hr", available_to=["group:hr"], agents={"writer": DataAccess.WRITE})
    await t.conversation("c1")
    await t.conversation("e1", channel="embed")
    return t


def verdict(t: StorageToolWorld, c: ToolCall) -> PolicyVerdict:
    decision = t.rule.evaluate(c)
    assert decision is not None
    return decision.verdict


async def test_reading_is_allowed_to_any_granted_agent(tmp_path) -> None:
    t = await world(tmp_path)
    bob = t.world.bob
    for agent in ("writer", "asker", "reader"):
        assert verdict(t, call(bob, agent=agent)) is PolicyVerdict.ALLOW
        assert verdict(t, call(bob, "file_list", agent=agent)) is PolicyVerdict.ALLOW
    assert verdict(t, call(bob, agent="stranger")) is PolicyVerdict.DENY
    assert verdict(t, call(bob, agent=None)) is PolicyVerdict.DENY


async def test_writing_follows_the_grant(tmp_path) -> None:
    t = await world(tmp_path)
    bob = t.world.bob
    assert verdict(t, call(bob, "file_write", agent="writer", content="x")) is PolicyVerdict.ALLOW
    asked = t.rule.evaluate(call(bob, "file_write", agent="asker", content="# Hello"))
    assert asked is not None and asked.verdict is PolicyVerdict.ASK
    assert asked.preview is not None and asked.preview.sections[0].body == "# Hello"
    assert verdict(t, call(bob, "file_write", agent="reader")) is PolicyVerdict.DENY


async def test_a_delete_always_asks(tmp_path) -> None:
    t = await world(tmp_path)
    assert verdict(t, call(t.world.bob, "file_delete", agent="writer")) is PolicyVerdict.ASK
    assert verdict(t, call(t.world.bob, "file_delete", agent="reader")) is PolicyVerdict.DENY


async def test_an_agent_writes_only_for_a_user_who_may_write(tmp_path) -> None:
    t = await world(tmp_path)
    denied = t.rule.evaluate(call(t.world.bob, "file_write", storage="published"))
    assert denied is not None and denied.verdict is PolicyVerdict.DENY
    assert "Bob may not change" in denied.reason
    assert verdict(t, call(t.world.bob, storage="published")) is PolicyVerdict.ALLOW
    alice = t.world.alice  # an administrator writes everywhere
    assert verdict(t, call(alice, "file_write", storage="published")) is PolicyVerdict.ALLOW


async def test_a_user_outside_the_storage_and_an_embedded_chat_are_refused(tmp_path) -> None:
    t = await world(tmp_path)
    assert verdict(t, call(t.world.bob, storage="hr")) is PolicyVerdict.DENY
    assert verdict(t, call(t.world.alice, storage="hr")) is PolicyVerdict.ALLOW
    assert verdict(t, call(t.world.alice, cid="e1")) is PolicyVerdict.DENY
    assert verdict(t, call(t.world.alice, storage="nope")) is PolicyVerdict.DENY


async def test_other_tools_are_not_its_business(tmp_path) -> None:
    t = await world(tmp_path)
    other = ToolCall(
        tool_name="mcp__aios__data_get",
        tool_input={},
        user=t.world.bob,
        conversation_id="c1",
        agent="writer",
    )
    assert t.rule.evaluate(other) is None
