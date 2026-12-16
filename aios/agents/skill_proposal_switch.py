from aios.entities.agents.agent import Agent


class SkillProposalSwitch:
    """Whether an agent may propose skills: only when an administrator switched its
    `propose_skills` on. Off by default for every agent, so proposals start only
    where somebody chose to review them."""

    def on(self, agent: Agent) -> bool:
        return agent.propose_skills is True
