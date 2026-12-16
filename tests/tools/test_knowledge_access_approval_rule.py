from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.users.user import User
from tests.tools.knowledge_tool_world import KnowledgeToolWorld

TOOL = "mcp__aios__knowledge_search"


def call(
    user: User, collection: str = "sops", agent: str | None = "helpdesk", cid: str = "c1"
) -> ToolCall:
    return ToolCall(
        tool_name=TOOL,
        tool_input={"collection": collection, "query": "x"},
        user=user,
        conversation_id=cid,
        agent=agent,
    )


async def world(tmp_path) -> KnowledgeToolWorld:
    t = await KnowledgeToolWorld(tmp_path).setup()
    await t.knowledge.collection("sops", agents=["helpdesk"], available_to=["everyone"])
    await t.conversation("c1")
    return t


def verdict(t: KnowledgeToolWorld, c: ToolCall) -> PolicyVerdict:
    decision = t.rule.evaluate(c)
    assert decision is not None
    return decision.verdict


async def test_a_granted_agent_searches_without_asking_anyone(tmp_path) -> None:
    t = await world(tmp_path)
    assert verdict(t, call(t.world.bob)) is PolicyVerdict.ALLOW


async def test_an_agent_the_collection_does_not_name_is_refused(tmp_path) -> None:
    t = await world(tmp_path)
    assert verdict(t, call(t.world.alice, agent="orchestrator")) is PolicyVerdict.DENY
    assert verdict(t, call(t.world.alice, agent=None)) is PolicyVerdict.DENY


async def test_a_user_outside_the_audience_is_refused(tmp_path) -> None:
    t = await world(tmp_path)
    await t.knowledge.collection("hr", agents=["helpdesk"], available_to=["group:hr"])
    assert verdict(t, call(t.world.bob, "hr")) is PolicyVerdict.DENY
    # Administrators are in every audience.
    assert verdict(t, call(t.world.alice, "hr")) is PolicyVerdict.ALLOW


async def test_a_switched_off_or_unknown_collection_is_refused(tmp_path) -> None:
    t = await world(tmp_path)
    await t.knowledge.collection(
        "old", agents=["helpdesk"], available_to=["everyone"], enabled=False
    )
    assert verdict(t, call(t.world.alice, "old")) is PolicyVerdict.DENY
    assert verdict(t, call(t.world.alice, "nope")) is PolicyVerdict.DENY


async def test_an_embedded_chat_bound_to_collections_reaches_only_those(tmp_path) -> None:
    t = await world(tmp_path)
    await t.knowledge.collection("hr", agents=["helpdesk"], available_to=["everyone"])
    await t.embed("helpdesk", "helpdesk", ["sops"])
    await t.conversation("e1", channel="embed", address="helpdesk")
    assert verdict(t, call(t.world.bob, "sops", cid="e1")) is PolicyVerdict.ALLOW
    decision = t.rule.evaluate(call(t.world.bob, "hr", cid="e1"))
    assert decision is not None and decision.verdict is PolicyVerdict.DENY
    assert "only from sops" in decision.reason


async def test_other_tools_are_not_its_business(tmp_path) -> None:
    t = await world(tmp_path)
    other = call(t.world.bob).model_copy(update={"tool_name": "mcp__aios__data_get"})
    assert t.rule.evaluate(other) is None
