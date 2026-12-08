from aios.approvals.deny_list_rule import DenyListRule
from aios.approvals.known_tools_rule import KnownToolsRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_approval_rule import ToolApprovalRule
from aios.approvals.tool_call import ToolCall
from aios.config.app_config import AppConfig
from aios.entities.agents.agent import Agent
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_document_store import InMemoryDocumentStore

USER = User(id="u", name="U")
ASK, ALLOW, DENY = PolicyVerdict.ASK, PolicyVerdict.ALLOW, PolicyVerdict.DENY


def _call(tool: str, agent: str = "orchestrator") -> ToolCall:
    return ToolCall(tool_name=tool, tool_input={}, user=USER, conversation_id="c", agent=agent)


def _agents() -> Collection[Agent]:
    return Collection(CollectionDefinition(name="agents", entity=Agent), InMemoryDocumentStore())


async def _approvals(config: dict, **agents: dict[str, str]) -> PermissionSettings:
    store = _agents()
    for name, approvals in agents.items():
        await store.put(Agent(id=name, description="d", prompt="p", permissions=approvals))
    # Written the older way (`approval.tools`), read as `permissions`.
    settings = AppConfig.model_validate({"approval": config}).permissions
    return PermissionSettings(lambda: settings, store, ConfigurableCollections())


def _policy(approvals: PermissionSettings) -> RuleBasedApprovalPolicy:
    return RuleBasedApprovalPolicy(
        [
            KnownToolsRule(lambda: ["WebSearch", "WebFetch"], lambda: ["mcp__aios__", "mcp__x__"]),
            DenyListRule(approvals),
            ToolApprovalRule(approvals),
        ]
    )


async def test_unknown_tools_are_denied() -> None:
    policy = _policy(await _approvals({}))
    assert policy.evaluate(_call("Bash")).verdict is DENY
    assert policy.evaluate(_call("mcp__other__x")).verdict is DENY


async def test_known_tools_are_allowed() -> None:
    policy = _policy(await _approvals({}))
    assert policy.evaluate(_call("WebSearch")).verdict is ALLOW
    assert policy.evaluate(_call("mcp__aios__data_query")).verdict is ALLOW


async def test_configured_tools_are_asked_or_denied() -> None:
    policy = _policy(await _approvals({"tools": {"WebFetch": "ask", "mcp__x__*": "deny"}}))
    decision = policy.evaluate(_call("WebFetch"))
    assert decision.verdict is ASK and "WebFetch" in decision.question
    assert policy.evaluate(_call("mcp__x__send")).verdict is DENY


async def test_the_former_lists_still_read() -> None:
    config = AppConfig.model_validate(
        {
            "approval": {
                "always": ["WebFetch"],
                "deny": ["mcp__x__send"],
                "tools": {"WebFetch": "allow"},
                "timeout_seconds": 60,
            },
            "collection_access": {"users": "read"},
            "permissions": {"data:users": "none"},
        }
    )
    assert config.permissions == {
        "WebFetch": ToolApproval.ALLOW,
        "mcp__x__send": ToolApproval.DENY,
        "data:users": DataAccess.NONE,
    }
    assert config.approval.timeout_seconds == 60
    assert "always" not in config.approval.model_dump()


async def test_an_agent_s_own_setting_wins_over_ask_and_allow() -> None:
    approvals = await _approvals(
        {"tools": {"WebFetch": "ask", "mcp__x__*": "ask"}},
        careful={"WebSearch": "ask"},
        trusted={"WebFetch": "allow", "mcp__x__*": "allow", "mcp__x__send": "ask"},
    )
    policy = _policy(approvals)
    assert policy.evaluate(_call("WebSearch", "careful")).verdict is ASK
    assert policy.evaluate(_call("WebSearch")).verdict is ALLOW
    assert policy.evaluate(_call("WebFetch", "trusted")).verdict is ALLOW
    assert policy.evaluate(_call("WebFetch")).verdict is ASK
    assert policy.evaluate(_call("mcp__x__read", "trusted")).verdict is ALLOW
    assert policy.evaluate(_call("mcp__x__send", "trusted")).verdict is ASK


async def test_a_global_deny_holds_for_every_agent() -> None:
    approvals = await _approvals(
        {"tools": {"mcp__x__send": "deny"}}, trusted={"mcp__x__send": "allow"}
    )
    assert _policy(approvals).evaluate(_call("mcp__x__send", "trusted")).verdict is DENY
