from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.agent import Agent
from aios.entities.users.user import User
from aios.skill_proposals.skill_proposal_rule import SkillProposalRule
from tests.agents.agent_world import AgentWorld
from tests.skill_proposals.proposal_world import ProposalWorld

TOOL = "mcp__aios__propose_skill"


def _call(agent: str | None, tool: str = TOOL) -> ToolCall:
    return ToolCall(
        tool_name=tool,
        tool_input={},
        user=User(id="bob", name="Bob"),
        conversation_id="c",
        agent=agent,
    )


async def test_only_a_switched_on_agent_proposes(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    rule = SkillProposalRule(w.agents, w.switch)
    assert rule.evaluate(_call("general")).verdict is PolicyVerdict.ALLOW
    memory = rule.evaluate(_call("memory"))
    assert memory.verdict is PolicyVerdict.DENY and "setting is off" in memory.reason
    assert rule.evaluate(_call(None)).verdict is PolicyVerdict.DENY
    assert rule.evaluate(_call("nobody")).verdict is PolicyVerdict.DENY
    assert rule.evaluate(_call("general", "mcp__aios__send_message")) is None


async def test_the_agents_own_setting_wins_both_ways(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    rule = SkillProposalRule(w.agents, w.switch)
    for name, value in (("general", False), ("memory", True)):
        agent = w.agents.get(name)
        assert agent is not None
        await w.agents.save(agent.model_copy(update={"propose_skills": value}))
    assert rule.evaluate(_call("general")).verdict is PolicyVerdict.DENY
    assert rule.evaluate(_call("memory")).verdict is PolicyVerdict.ALLOW
    assert not w.switch.on(Agent(id="x", description="d", prompt="p"))  # default: off


def test_no_grant_is_needed_the_setting_is_the_grant(tmp_path) -> None:
    w = AgentWorld(tmp_path)
    # calendar has no `aios` connector at all: the grant rule leaves it to the setting.
    assert w.rule.evaluate(_call("calendar")) is None
