from collections.abc import Callable

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.host_scope import HOST_TOOLS
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall


class KnownToolsRule(ApprovalRule):
    """Denies every tool that is not explicitly enabled.

    Both are asked for on every call: connectors can be switched on and off, and
    `agent.builtin_tools` changed, while ai-os runs. A turn on a runner may also
    use the host tools (Bash); `HostAccessRule` decides those.
    """

    def __init__(
        self, builtin_tools: Callable[[], list[str]], tool_prefixes: Callable[[], list[str]]
    ) -> None:
        self._builtin = builtin_tools
        self._prefixes = tool_prefixes

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.host is not None and call.tool_name in HOST_TOOLS:
            return None
        if call.tool_name in self._builtin() or call.tool_name.startswith(tuple(self._prefixes())):
            return None
        return PolicyDecision.deny(f"The tool {call.tool_name} is not enabled for ai-os.")
