from aios.approvals.host_access_rule import HostAccessRule
from aios.approvals.host_scope import HostScope
from aios.approvals.known_tools_rule import KnownToolsRule
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.runners.host_access import HostAccess
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_document_store import InMemoryDocumentStore

USER = User(id="u", name="U")
ASK, DENY = PolicyVerdict.ASK, PolicyVerdict.DENY


def _scope(access: HostAccess, shell: bool = True) -> HostScope:
    return HostScope(
        runner="mac",
        access=access,
        workdir="/tmp/w/c-local",
        read_roots=["/Users/p/Documents"],
        write_roots=["/Users/p/Projects"],
        shell=shell,
    )


def _call(tool: str, scope: HostScope | None, **tool_input: object) -> ToolCall:
    return ToolCall(
        tool_name=tool,
        tool_input=dict(tool_input),
        user=USER,
        conversation_id="c",
        agent="local",
        host=scope,
    )


async def _rule(**approvals: str) -> HostAccessRule:
    agents = Collection(CollectionDefinition(name="agents", entity=Agent), InMemoryDocumentStore())
    await agents.put(Agent(id="local", description="d", prompt="p", permissions=approvals))
    return HostAccessRule(PermissionSettings(dict, agents, ConfigurableCollections()))


async def test_in_the_sandbox_only_the_runs_own_folder_is_reached() -> None:
    rule = await _rule()
    scope = _scope(HostAccess.SANDBOX)
    assert rule.evaluate(_call("Read", scope, file_path="/tmp/w/c-local/a.txt")) is None
    assert rule.evaluate(_call("Write", scope, file_path="/tmp/w/c-local/b")) is None
    for path in ["/Users/p/Documents/x", "/tmp/w/c-local/../other/x", "/etc/passwd"]:
        assert rule.evaluate(_call("Read", scope, file_path=path)).verdict is DENY  # type: ignore[union-attr]


async def test_files_reaches_the_shared_folders_and_writes_only_where_allowed() -> None:
    rule = await _rule()
    scope = _scope(HostAccess.FILES)
    assert rule.evaluate(_call("Read", scope, file_path="/Users/p/Documents/x")) is None
    assert rule.evaluate(_call("Grep", scope, path="/Users/p/Projects")) is None
    denied = rule.evaluate(_call("Edit", scope, file_path="/Users/p/Documents/x"))
    assert denied is not None and denied.verdict is DENY
    assert rule.evaluate(_call("Edit", scope, file_path="/Users/p/Projects/x")) is None
    glob = rule.evaluate(_call("Glob", scope, path="/Users/p/Projects", pattern="../*"))
    assert glob is not None and glob.verdict is DENY


async def test_full_reaches_everything() -> None:
    rule = await _rule()
    assert rule.evaluate(_call("Read", _scope(HostAccess.FULL), file_path="/etc/hosts")) is None


async def test_bash_asks_unless_allowed_and_never_leaves_the_sandbox() -> None:
    sandbox = _scope(HostAccess.SANDBOX)
    asked = (await _rule()).evaluate(_call("Bash", sandbox, command="ls"))
    assert asked is not None and asked.verdict is ASK and "mac" in asked.question
    allowed = await _rule(Bash="allow")
    assert allowed.evaluate(_call("Bash", sandbox, command="ls")) is None
    escape = allowed.evaluate(_call("Bash", sandbox, command="ls", dangerouslyDisableSandbox=True))
    assert escape is not None and escape.verdict is DENY
    shell = allowed.evaluate(
        _call("Bash", _scope(HostAccess.SHELL), command="ls", dangerouslyDisableSandbox=True)
    )
    assert shell is None


async def test_bash_without_a_sandbox_or_grant_is_refused() -> None:
    refused = (await _rule()).evaluate(_call("Bash", _scope(HostAccess.FILES, shell=False)))
    assert refused is not None and refused.verdict is DENY


async def test_bash_is_known_only_on_a_runner() -> None:
    known = KnownToolsRule(lambda: ["Read"], lambda: ["mcp__aios__"])
    assert known.evaluate(_call("Bash", None)).verdict is DENY  # type: ignore[union-attr]
    assert known.evaluate(_call("Bash", _scope(HostAccess.SHELL))) is None


async def test_a_turn_in_ai_os_itself_is_left_to_the_other_rules() -> None:
    assert (await _rule()).evaluate(_call("Read", None, file_path="/etc/passwd")) is None
