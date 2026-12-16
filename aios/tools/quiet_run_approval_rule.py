from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.conversations.conversation import Conversation
from aios.storage.collection import Collection

ASK_HUMAN = "mcp__aios__ask_human"


class QuietRunApprovalRule(ApprovalRule):
    """Refuses `ask_human` in a quiet trigger run's conversation while it is hidden:
    nobody would see the question, and the run would wait for ever. The agent is
    told to report instead, which is what shows the conversation to the user."""

    def __init__(self, conversations: Collection[Conversation]) -> None:
        self._conversations = conversations

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != ASK_HUMAN:
            return None
        conversation = self._conversations.get(call.conversation_id)
        if conversation is None or not conversation.hidden:
            return None
        return PolicyDecision.deny(
            "Nobody sees a question in this run. If it needs the user, do not call "
            "nothing_to_report: say so in your reply, which is sent to them."
        )
