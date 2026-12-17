from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from mcp import MCPError, types

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.tool_call import ToolCall
from aios.audit.audit_trail import AuditTrail
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.web.mcp.mcp_connector_rule import McpConnectorRule
from aios.web.mcp.mcp_connector_tools import McpConnectorTools
from aios.web.mcp.mcp_offer import McpOffer
from aios.web.web_caller import WebCaller
from tests.fakes.fake_clock import FakeClock

BOB = User(
    id="bob",
    name="Bob",
    accounts=[ChannelAccount(channel="web", address="bob@x")],
    group_ids=["readers", "senders"],
)
CALLER = WebCaller(user=BOB, account=BOB.accounts[0], permissions=set())


def _tool(name: str) -> types.Tool:
    return types.Tool(name=name, description=f"does {name}", input_schema={"type": "object"})


class _Session:
    def __init__(self, server: dict[str, Any], calls: list[tuple[str, str, dict]]) -> None:
        self._server = server
        self._calls = calls

    async def list_tools(self) -> types.ListToolsResult:
        if self._server.get("broken"):
            raise RuntimeError("down")
        return types.ListToolsResult(tools=[_tool("search"), _tool("send")])

    async def call_tool(self, name: str, arguments: dict) -> types.CallToolResult:
        self._calls.append((self._server["name"], name, arguments))
        if arguments.get("fail") == "own":
            raise MCPError(-32000, "the mailbox is full")
        if arguments.get("fail") == "other":
            raise RuntimeError("https://x?key=SECRET timed out")
        return types.CallToolResult(content=[types.TextContent(text=f"{name} done")])


class _Opener:
    def __init__(self) -> None:
        self.calls: list[tuple[str, str, dict]] = []

    @asynccontextmanager
    async def open(self, config: dict[str, Any]) -> AsyncIterator[_Session]:
        yield _Session(config, self.calls)


class _Catalog:
    """What `McpConnectorTools` asks a `ConnectorCatalog`."""

    def __init__(self) -> None:
        self.enabled = {"mail", "broken", "off", "mine"}
        self.switched_off = {"off"}
        self.not_signed_in = {"mine"}

    def unavailable_for(self, user: User | None) -> list[str]:
        return sorted(self.not_signed_in)

    def is_enabled(self, name: str) -> bool:
        return name in self.enabled and name not in self.switched_off

    def available_to(self, name: str, user: User | None, audience: Any) -> bool:
        return True

    def server_config(self, name: str, user: User | None = None) -> dict[str, Any] | None:
        return {"name": name, "user": user.id if user else None, "broken": name == "broken"}


class _AskForSend(ApprovalRule):
    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        return PolicyDecision.ask("Send it?") if call.tool_name.endswith("__send") else None


class _Approvals:
    def __init__(self, answer: str | None) -> None:
        self.answer = answer
        self.asked: list[str] = []

    async def request(self, conversation_id: str, binding: ChannelBinding, question: str, *a, **k):  # type: ignore[no-untyped-def]
        self.asked.append(question)
        return self.answer


class _Conversation:
    def __init__(self) -> None:
        self.notes: list[str] = []

    async def open(self, caller: WebCaller) -> tuple[str, ChannelBinding]:
        return "c1", ChannelBinding(channel="web", address="bob@x", thread="mcp-bob")

    async def note(self, conversation_id: str, caller: WebCaller, text: str) -> None:
        self.notes.append(text)


async def _tools(
    readers: dict[str, list[str]],
    senders: dict[str, list[str]] | None = None,
    answer: str | None = "Yes",
) -> tuple[McpConnectorTools, _Opener, _Approvals, _Conversation, AuditTrail]:
    groups = Collection(CollectionDefinition(name="groups", entity=Group), InMemoryDocumentStore())
    mcp = {Permission.CHAT, Permission.MCP}
    await groups.put(Group(id="readers", name="Readers", permissions=mcp, mcp_tools=readers))
    await groups.put(Group(id="senders", name="Senders", permissions=mcp, mcp_tools=senders or {}))
    offer = McpOffer(groups)
    catalog = _Catalog()
    opener = _Opener()
    approvals = _Approvals(answer)
    conversation = _Conversation()
    trail = AuditTrail(InMemoryAppendLog(), FakeClock())
    policy = RuleBasedApprovalPolicy(
        [McpConnectorRule(offer, catalog, None), _AskForSend()]  # type: ignore[arg-type]
    )
    tools = McpConnectorTools(
        offer,
        catalog,  # type: ignore[arg-type]
        None,  # type: ignore[arg-type]
        opener,  # type: ignore[arg-type]
        policy,
        approvals,  # type: ignore[arg-type]
        conversation,  # type: ignore[arg-type]
        trail,
    )
    return tools, opener, approvals, conversation, trail


async def _nothing() -> None:
    return None


def _text(result: types.CallToolResult) -> str:
    return "\n".join(part.text for part in result.content)  # type: ignore[union-attr]


async def test_only_offered_tools_of_reachable_connectors_are_listed() -> None:
    tools, _, _, _, _ = await _tools(
        {"mail": ["search"], "broken": ["*"], "off": ["*"], "mine": ["*"], "aios": ["*"]}
    )
    listed = await tools.tools(CALLER)
    assert [t.name for t in listed] == ["mail__search"]
    assert listed[0].description == "[mail] does search"


async def test_a_call_runs_as_the_user_and_is_recorded() -> None:
    tools, opener, approvals, conversation, trail = await _tools({"mail": ["*"]})
    result = await tools.call(CALLER, "mail__search", {"q": "x"}, _nothing)
    assert not result.is_error and _text(result) == "search done"
    assert opener.calls == [("mail", "search", {"q": "x"})]
    assert approvals.asked == []
    assert conversation.notes == ["Called mail__search"]
    [entry] = await trail.entries()
    assert (entry.area, entry.item) == ("mcp", "mail__search")


async def test_a_tool_that_is_not_offered_is_refused_without_running() -> None:
    tools, opener, _, _, _ = await _tools({"mail": ["search"]})
    for name in ("mail__send", "other__search", "aios__data_query"):
        result = await tools.call(CALLER, name, {}, _nothing)
        assert result.is_error
    assert opener.calls == []


async def test_a_tool_set_to_ask_waits_for_the_user_s_answer() -> None:
    tools, opener, approvals, _, _ = await _tools({"mail": ["*"]}, answer="Yes")
    result = await tools.call(CALLER, "mail__send", {"to": "a"}, _nothing)
    assert not result.is_error and approvals.asked == ["MCP: Send it?"]
    assert opener.calls == [("mail", "send", {"to": "a"})]

    for answer, says in (("No", "declined"), (None, "Nobody approved")):
        tools, opener, _, _, _ = await _tools({"mail": ["*"]}, answer=answer)
        refused = await tools.call(CALLER, "mail__send", {"to": "a"}, _nothing)
        assert refused.is_error and says in _text(refused)
        assert opener.calls == []


async def test_a_connector_s_own_error_is_passed_on_anything_else_is_not() -> None:
    tools, _, _, _, _ = await _tools({"mail": ["*"]})
    own = await tools.call(CALLER, "mail__search", {"fail": "own"}, _nothing)
    assert own.is_error and "the mailbox is full" in _text(own)
    other = await tools.call(CALLER, "mail__search", {"fail": "other"}, _nothing)
    assert other.is_error and "SECRET" not in _text(other)


async def test_a_user_gets_what_all_their_groups_offer_and_nothing_else() -> None:
    tools, opener, _, _, _ = await _tools({"mail": ["search"]}, {"mail": ["send"]})
    assert [t.name for t in await tools.tools(CALLER)] == ["mail__search", "mail__send"]
    outsider = CALLER.model_copy(update={"user": BOB.model_copy(update={"group_ids": ["x"]})})
    assert await tools.tools(outsider) == []
    refused = await tools.call(outsider, "mail__search", {}, _nothing)
    assert refused.is_error and opener.calls == []


async def test_a_group_without_the_mcp_right_offers_nothing() -> None:
    groups = Collection(CollectionDefinition(name="groups", entity=Group), InMemoryDocumentStore())
    await groups.put(Group(id="readers", name="R", permissions={Permission.MCP}, mcp_tools={}))
    await groups.put(
        Group(id="senders", name="S", permissions={Permission.CHAT}, mcp_tools={"mail": ["*"]})
    )
    assert McpOffer(groups).of(BOB) == {}
    admins = Group(
        id="senders", name="S", permissions={Permission.ADMINISTER}, mcp_tools={"mail": ["*"]}
    )
    await groups.put(admins)  # administer brings the mcp right
    assert McpOffer(groups).of(BOB) == {"mail": {"*"}}
