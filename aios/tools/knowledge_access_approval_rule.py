from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.knowledge_search_tool import KnowledgeSearchTool


class KnowledgeAccessApprovalRule(ApprovalRule):
    """A knowledge search is the grant of the collection searched, checked here for
    each call as connector grants are: refused unless the collection is on, names
    the calling agent in `agents`, is available to the turn's user and, in an
    embedded chat bound to collections, is one of them. Otherwise allowed: reading
    what the agent was granted asks nobody, so an anonymous visitor's chat, which
    may ask nobody, works too."""

    TOOL = AiosToolServer.TOOL_PREFIX + KnowledgeSearchTool.NAME

    def __init__(self, access: KnowledgeAccess) -> None:
        self._access = access

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != self.TOOL:
            return None
        name = str(call.tool_input.get("collection", ""))
        refusal = self._access.refusal(name, call.agent, call.user, call.conversation_id)
        if refusal is not None:
            return PolicyDecision.deny(refusal)
        return PolicyDecision.allow()
