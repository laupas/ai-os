from aios.agents.agent_grant_rule import AgentGrantRule
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.memories.memory import Memory
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.tools.data_access_approval_rule import DataAccessApprovalRule
from tests.fakes.world import World

ALLOW, ASK, DENY = PolicyVerdict.ALLOW, PolicyVerdict.ASK, PolicyVerdict.DENY


async def _world(**agents: dict[str, str]) -> tuple[World, Collection[Memory]]:
    """Memories configurable and writable without asking, like ai-os's own."""
    world = await World().setup()
    memories: Collection[Memory] = Collection(
        CollectionDefinition(
            name="memories",
            entity=Memory,
            agent_access=AgentAccess.WRITE,
            agent_writes_need_approval=False,
            owner_field="user_id",
        ),
        world.store,
    )
    world.configurable.apply(memories.definition)
    world.configurable.apply(world.users.definition)
    world.registry = CollectionRegistry([*world.registry.all(), memories])
    # As aios.yaml says after the migration: a collection it does not name is none.
    world.permission_values = {"data:memories": DataAccess.WRITE, "data:users": DataAccess.WRITE}
    for name, permissions in agents.items():
        await world.agents.put(Agent(id=name, description="d", prompt="p", permissions=permissions))
    return world, memories


def _put(world: World, agent: str, collection: str = "memories") -> ToolCall:
    return ToolCall(
        tool_name="mcp__aios__data_put",
        tool_input={"collection": collection, "document": {"text": "x", "user_id": "alice"}},
        user=world.alice,
        conversation_id="c",
        agent=agent,
    )


def _verdict(world: World, call: ToolCall) -> PolicyVerdict:
    decision = DataAccessApprovalRule(world.registry, world.permissions).evaluate(call)
    assert decision is not None
    return decision.verdict


async def test_an_agent_inherits_the_global_setting() -> None:
    world, memories = await _world(fresh={})
    assert world.permissions.data("fresh", memories.definition) is DataAccess.WRITE
    assert _verdict(world, _put(world, "fresh")) is ALLOW

    world.permission_values = {"data:memories": DataAccess.READ}
    assert _verdict(world, _put(world, "fresh")) is DENY
    world.permission_values = {"data:memories": DataAccess.ASK}
    assert _verdict(world, _put(world, "fresh")) is ASK


async def test_a_collection_aios_yaml_does_not_name_is_none() -> None:
    world, memories = await _world(greedy={"data:memories": "write"})
    world.permission_values = {}
    assert world.permissions.global_data(memories.definition) is DataAccess.NONE
    assert world.permissions.data("greedy", memories.definition) is DataAccess.NONE
    assert _verdict(world, _put(world, "greedy")) is DENY


async def test_an_agent_s_own_setting_overrides_but_never_a_global_none() -> None:
    world, memories = await _world(
        reader={"data:memories": "read"},
        blind={"data:memories": "none", "data:users": "none"},
        writer={"data:users": "write"},
    )
    assert _verdict(world, _put(world, "reader")) is DENY
    assert _verdict(world, _put(world, "blind")) is DENY
    assert world.permissions.data("blind", world.users.definition) is DataAccess.NONE

    world.permission_values = {"data:users": DataAccess.READ}
    # Users' writes always ask, whatever an agent is given.
    assert _verdict(world, _put(world, "writer", "users")) is ASK
    world.permission_values = {"data:users": DataAccess.NONE}
    assert _verdict(world, _put(world, "writer", "users")) is DENY


async def test_a_collection_that_is_not_configurable_keeps_its_own_access() -> None:
    world, _ = await _world(greedy={"data:roles": "write"})
    world.permission_values = {"data:roles": DataAccess.WRITE}
    assert world.permissions.data("greedy", world.roles.definition) is DataAccess.NONE
    assert world.permissions.ceiling(world.roles.definition) is DataAccess.NONE


async def test_tool_settings_follow_the_same_order() -> None:
    world, _ = await _world(trusted={"mcp__x__*": "allow", "mcp__x__send": "ask"})
    world.permission_values = {"mcp__x__*": ToolApproval.ASK, "mcp__x__drop": ToolApproval.DENY}
    assert world.permissions.tool("trusted", "mcp__x__read") is ToolApproval.ALLOW
    assert world.permissions.tool("trusted", "mcp__x__send") is ToolApproval.ASK
    assert world.permissions.tool("trusted", "mcp__x__drop") is ToolApproval.DENY
    assert world.permissions.tool("other", "mcp__x__read") is ToolApproval.ASK


async def test_every_agent_has_the_data_tools_without_a_grant() -> None:
    from aios.agents.agent_catalog import AgentCatalog
    from aios.connectors.connector_catalog import ConnectorCatalog
    from aios.entities.connectors.connector import Connector
    from aios.users.permission_audience import PermissionAudience

    world, _ = await _world()
    await world.agents.put(
        Agent(
            id="plain",
            description="d",
            prompt="p",
            available_to=["everyone"],
            connectors={"aios": ["ask_human"]},
        )
    )
    connectors: Collection[Connector] = Collection(
        CollectionDefinition(name="connectors", entity=Connector), world.store
    )
    rule = AgentGrantRule(
        AgentCatalog(world.agents, PermissionAudience(world.authorizer)),
        ConnectorCatalog(connectors, builtin_tools=["ask_human", "data_put", "send_message"]),
        PermissionAudience(world.authorizer),
    )

    def call(tool: str) -> ToolCall:
        return ToolCall(
            tool_name=f"mcp__aios__{tool}",
            tool_input={},
            user=world.alice,
            conversation_id="c",
            agent="plain",
        )

    assert rule.evaluate(call("data_put")) is None
    assert rule.evaluate(call("ask_human")) is None
    denied = rule.evaluate(call("send_message"))
    assert denied is not None and denied.verdict is DENY
