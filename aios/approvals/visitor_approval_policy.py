from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection

ASK_HUMAN = "mcp__aios__ask_human"


class VisitorApprovalPolicy(ApprovalPolicy):
    """In an anonymous visitor's conversation (`ConversationContext.visitor`) nobody
    is there to ask: whatever `inner` would put to a human is refused at once, and so
    is asking the visitor a question with buttons (the agent asks in its reply). Any
    other conversation gets `inner`'s decision unchanged."""

    def __init__(self, inner: ApprovalPolicy, conversations: Collection[Conversation]) -> None:
        self._inner = inner
        self._conversations = conversations

    def evaluate(self, call: ToolCall) -> PolicyDecision:
        decision = self._inner.evaluate(call)
        if decision.verdict is PolicyVerdict.DENY or not self._visitor(call.conversation_id):
            return decision
        if call.tool_name == ASK_HUMAN:
            return PolicyDecision.deny(
                "This is an anonymous chat: ask the visitor in your reply instead."
            )
        if decision.verdict is PolicyVerdict.ASK:
            return PolicyDecision.deny(
                "This is an anonymous chat, where nobody may approve this. Do without it, "
                "and tell the visitor it is not possible here."
            )
        return decision

    def _visitor(self, conversation_id: str) -> bool:
        conversation = self._conversations.get(conversation_id)
        context = conversation.context if conversation is not None else None
        return context is not None and context.visitor is not None
