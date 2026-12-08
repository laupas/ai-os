from datetime import UTC, datetime

from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.approvals.visitor_approval_policy import VisitorApprovalPolicy
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore

NOW = datetime(2026, 12, 8, tzinfo=UTC)


class _Fixed(ApprovalPolicy):
    def __init__(self, decision: PolicyDecision) -> None:
        self.decision = decision

    def evaluate(self, call: ToolCall) -> PolicyDecision:
        return self.decision


def _call(conversation: str, tool: str = "mcp__gcal__create-event") -> ToolCall:
    return ToolCall(
        tool_name=tool, tool_input={}, user=User(id="g", name="Guest"), conversation_id=conversation
    )


async def test_an_anonymous_chat_refuses_what_would_be_asked() -> None:
    conversations: Collection[Conversation] = Collection(
        CollectionDefinition(name="conversations", entity=Conversation), InMemoryDocumentStore()
    )
    context = ConversationContext(source="faq", visitor="abc")
    await conversations.put(Conversation(id="v", created_at=NOW, updated_at=NOW, context=context))
    await conversations.put(Conversation(id="n", created_at=NOW, updated_at=NOW))
    inner = _Fixed(PolicyDecision.ask("Create it?"))
    policy = VisitorApprovalPolicy(inner, conversations)

    assert policy.evaluate(_call("v")).verdict is PolicyVerdict.DENY
    assert policy.evaluate(_call("n")).verdict is PolicyVerdict.ASK
    inner.decision = PolicyDecision.allow()
    assert policy.evaluate(_call("v")).verdict is PolicyVerdict.ALLOW
    assert policy.evaluate(_call("v", "mcp__aios__ask_human")).verdict is PolicyVerdict.DENY
    assert policy.evaluate(_call("n", "mcp__aios__ask_human")).verdict is PolicyVerdict.ALLOW
