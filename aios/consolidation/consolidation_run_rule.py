from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.consolidation.consolidation_mark import MARK
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection


class ConsolidationRunRule(ApprovalRule):
    """A memory consolidation pass's turn uses no tool at all: everything it may read
    is in its prompt, and it only answers with the changes it proposes. ai-os applies
    them (`ConsolidationApplier`), so no write of the pass escapes the secret check,
    the kept versions, the audit trail or the approvals, and nobody is asked a
    question in a conversation nobody sees. Evaluated before every other rule."""

    def __init__(self, conversations: Collection[Conversation]) -> None:
        self._conversations = conversations

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        conversation = self._conversations.get(call.conversation_id)
        if conversation is None or conversation.trigger_id != MARK:
            return None
        return PolicyDecision.deny(
            "a memory consolidation pass uses no tools: answer with the plan only"
        )
