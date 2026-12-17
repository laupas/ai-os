from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.users.audience import Audience
from aios.web.mcp.mcp_offer import McpOffer


class McpConnectorRule(ApprovalRule):
    """The grants of a connector tool an MCP client calls directly, where no agent
    has any: one of the user's groups must offer the tool (`McpOffer`), and its
    connector be switched on and available to the user. Anything else is refused, ai-os's own tools
    included. Like an agent's grants it never allows: a granted call goes on to the
    rules after it (`deny`, a code connector's own approvals, `ask`)."""

    def __init__(self, offer: McpOffer, catalog: ConnectorCatalog, audience: Audience) -> None:
        self._offer = offer
        self._catalog = catalog
        self._audience = audience

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        parts = call.tool_name.split("__", 2)
        if len(parts) != 3 or parts[0] != "mcp" or parts[1] == ConnectorCatalog.BUILTIN:
            return PolicyDecision.deny(f"{call.tool_name} is not offered over MCP.")
        connector, tool = parts[1], parts[2]
        if not self._offer.offers(call.user, connector, tool):
            return PolicyDecision.deny(f"{connector} {tool} is not offered over MCP.")
        if not self._catalog.is_enabled(connector):
            return PolicyDecision.deny(f"The connector {connector} is switched off.")
        if not self._catalog.available_to(connector, call.user, self._audience):
            return PolicyDecision.deny(f"The connector {connector} is not available to you.")
        return None
