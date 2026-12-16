from datetime import UTC, datetime

from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.consolidation.consolidation_mark import MARK
from aios.consolidation.consolidation_run_rule import ConsolidationRunRule
from aios.entities.conversations.conversation import Conversation
from aios.entities.triggers.trigger import Trigger
from tests.fakes.world import World

NOW = datetime(2026, 12, 16, tzinfo=UTC)


async def test_every_tool_is_refused_in_a_pass_and_nowhere_else() -> None:
    world = await World().setup()
    await world.conversations.put(
        Conversation(id="pass", trigger_id=MARK, hidden=True, created_at=NOW, updated_at=NOW)
    )
    await world.conversations.put(
        Conversation(id="chat", trigger_id="morning", created_at=NOW, updated_at=NOW)
    )
    rule = ConsolidationRunRule(world.conversations)

    for tool in ("mcp__aios__data_put", "mcp__aios__data_query", "Read", "mcp__aios__ask_human"):
        call = ToolCall(tool_name=tool, tool_input={}, user=world.alice, conversation_id="pass")
        decision = rule.evaluate(call)
        assert decision is not None and decision.verdict is PolicyVerdict.DENY

    elsewhere = ToolCall(
        tool_name="mcp__aios__data_put", tool_input={}, user=world.alice, conversation_id="chat"
    )
    assert rule.evaluate(elsewhere) is None


def test_a_trigger_cannot_be_named_like_the_mark() -> None:
    assert not Trigger.NAME.match(MARK)
