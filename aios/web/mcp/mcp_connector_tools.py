import asyncio
import logging
import time
from typing import Any

from mcp import MCPError, types

from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.approval_service import ApprovalService
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.audit.audit_trail import AuditTrail
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.entities.audit.audit_action import AuditAction
from aios.users.audience import Audience
from aios.web.mcp.mcp_call_conversation import McpCallConversation
from aios.web.mcp.mcp_offer import ALL, McpOffer
from aios.web.mcp.mcp_wait import Keepalive, McpWait
from aios.web.web_caller import WebCaller

log = logging.getLogger(__name__)

SEPARATOR = "__"
"""Between connector and tool in the name an MCP client sees: `homey__list_devices`."""
YES, NO = "Yes", "No"
DEFINITIONS_SECONDS = 600.0
"""How long a connector's tool definitions are kept before asking it again."""


class McpConnectorTools:
    """The connector tools an MCP client calls directly, without an agent's turn, as
    the user its token belongs to: those the user's groups offer (`McpOffer`).

    Each call is decided as an agent's would be, less the agent: `policy` holds it
    to what the user's groups offer and the user may use (`McpConnectorRule`), then
    to `deny`, a code connector's own approvals and `ask`. A question is put to the
    user in their "MCP" conversation (`McpCallConversation`) and the call waits for
    the answer, as long as an approval waits anywhere; a No or no answer is a tool
    error. The connector is reached as in a turn of that user
    (`ConnectorCatalog.server_config`, with their own sign-in where it is
    `per_user`), and every call is recorded there and in the audit trail.

    The tools are listed from the connectors themselves; their definitions are
    kept for `DEFINITIONS_SECONDS`, since a stateless client lists them often. A
    connector that cannot be reached is left out of the list, not an error."""

    def __init__(
        self,
        offer: McpOffer,
        catalog: ConnectorCatalog,
        audience: Audience,
        opener: ConnectorClientOpener,
        policy: ApprovalPolicy,
        approvals: ApprovalService,
        conversation: McpCallConversation,
        trail: AuditTrail,
    ) -> None:
        self._offer = offer
        self._catalog = catalog
        self._audience = audience
        self._opener = opener
        self._policy = policy
        self._approvals = approvals
        self._conversation = conversation
        self._trail = trail
        self._definitions: dict[str, tuple[float, list[types.Tool]]] = {}

    @staticmethod
    def owns(name: str) -> bool:
        return SEPARATOR in name

    async def tools(self, caller: WebCaller) -> list[types.Tool]:
        mine = self._offer.of(caller.user)
        missing = set(self._catalog.unavailable_for(caller.user))
        offered: list[types.Tool] = []
        for connector in sorted(mine):
            if (
                connector in missing
                or connector == ConnectorCatalog.BUILTIN
                or not self._catalog.is_enabled(connector)
                or not self._catalog.available_to(connector, caller.user, self._audience)
            ):
                continue
            for tool in await self._defined(connector, caller):
                if ALL in mine[connector] or tool.name in mine[connector]:
                    offered.append(
                        tool.model_copy(
                            update={
                                "name": f"{connector}{SEPARATOR}{tool.name}",
                                "description": f"[{connector}] {tool.description or ''}".strip(),
                            }
                        )
                    )
        log.info(
            "mcp: %s lists %d connector tool(s) (offered: %s)",
            caller.user.name,
            len(offered),
            ", ".join(sorted(mine)) or "none",
        )
        return offered

    async def call(
        self, caller: WebCaller, name: str, arguments: dict[str, Any], keepalive: Keepalive
    ) -> types.CallToolResult:
        connector, _, tool = name.partition(SEPARATOR)
        conversation_id, binding = await self._conversation.open(caller)
        decision = self._policy.evaluate(
            ToolCall(
                tool_name=f"mcp{SEPARATOR}{connector}{SEPARATOR}{tool}",
                tool_input=arguments,
                user=caller.user,
                conversation_id=conversation_id,
                agent=None,
            )
        )
        if decision.verdict is PolicyVerdict.DENY:
            return _error(decision.reason or "not allowed")
        if decision.verdict is PolicyVerdict.ASK:
            asking = asyncio.ensure_future(
                self._approvals.request(
                    conversation_id,
                    binding,
                    f"MCP: {decision.question}",
                    [YES, NO],
                    decision.approver_permission,
                    preview=decision.preview.model_copy(
                        update={"title": f"MCP: {decision.preview.title}"}
                    )
                    if decision.preview
                    else None,
                    change=decision.change,
                    call=decision.call,
                    requester_id=caller.user.id,
                )
            )
            await McpWait.until(asking, keepalive, float("inf"))  # it times out by itself
            answer = asking.result()
            if answer is None:
                return _error("Nobody approved in time, so it was not done.")
            if answer != YES:
                await self._conversation.note(conversation_id, caller, f"Declined: {name}")
                return _error(f"{name} was declined.")
        server = self._catalog.server_config(connector, caller.user)
        if server is None:
            return _error(f"The connector {connector} cannot be reached.")
        running = asyncio.ensure_future(self._run(server, tool, arguments))
        await McpWait.until(running, keepalive, float("inf"))
        result = running.result()
        await self._conversation.note(conversation_id, caller, f"Called {name}")
        await self._trail.record("mcp", name, AuditAction.PERFORMED)
        return result

    async def _run(
        self, server: dict[str, Any], tool: str, arguments: dict[str, Any]
    ) -> types.CallToolResult:
        try:
            async with self._opener.open(server) as session:
                result = await session.call_tool(tool, arguments)
        except MCPError as exc:  # the connector's own words: it chose to say them
            return _error(exc.error.message)
        except Exception as exc:  # anything else may hold what must stay here
            log.warning("mcp: a direct call to %s failed: %s", tool, exc)
            return _error("The connector failed; the details are in ai-os's log.")
        if not isinstance(result, types.CallToolResult):
            return _error("The connector answered with something unexpected.")
        return result

    async def _defined(self, connector: str, caller: WebCaller) -> list[types.Tool]:
        kept = self._definitions.get(connector)
        if kept is not None and kept[0] > time.monotonic():
            return kept[1]
        server = self._catalog.server_config(connector, caller.user)
        if server is None:
            return []
        try:
            async with self._opener.open(server) as session:
                listed = (await session.list_tools()).tools
        except Exception as exc:
            log.warning("mcp: could not list the tools of %s: %s", connector, exc)
            return []
        self._definitions[connector] = (time.monotonic() + DEFINITIONS_SECONDS, listed)
        return listed


def _error(text: str) -> types.CallToolResult:
    return types.CallToolResult(content=[types.TextContent(text=text)], is_error=True)
