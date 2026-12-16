from pathlib import Path

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_catalog import SkillCatalog
from aios.agents.skill_proposal_switch import SkillProposalSwitch
from aios.config.skill_proposals_config import SkillProposalsConfig
from aios.entities.agents.agent import Agent
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.skill_proposals.skill_proposal import SkillProposal
from aios.entities.skills.skill import Skill
from aios.entities.variables.variable import Variable
from aios.skill_proposals.known_people_check import KnownPeopleCheck
from aios.skill_proposals.open_skill_proposals import OpenSkillProposals
from aios.skill_proposals.personal_data_check import PersonalDataCheck
from aios.skill_proposals.proposal_screen import ProposalScreen
from aios.skill_proposals.secret_pattern_check import SecretPatternCheck
from aios.skill_proposals.skill_proposal_applier import SkillProposalApplier
from aios.skill_proposals.skill_proposal_notifier import SkillProposalNotifier
from aios.skill_proposals.skill_proposal_preview import SkillProposalPreview
from aios.skill_proposals.skill_proposal_request import SkillProposalRequest
from aios.skill_proposals.skill_proposer import SkillProposer
from aios.skill_proposals.stored_secret_check import StoredSecretCheck
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.in_memory_document_store import InMemoryDocumentStore
from aios.variables.secret_box import SecretBox
from aios.variables.variable_resolver import VariableResolver
from tests.config_repo.repo_world import RepoWorld
from tests.fakes.open_audience import OpenAudience
from tests.fakes.world import World

KEY = "a test key, long enough for one"
METHOD = (
    "1. Ask for the month.\n2. Query the expenses connector for <account>.\n"
    "3. Sum by category and send the table to <recipient>.\n"
)


class RecordingNotifier(SkillProposalNotifier):
    def __init__(self) -> None:
        self.sent: list[str] = []

    async def notify(self, text: str) -> None:
        self.sent.append(text)


class ProposalWorld:
    """The core `World` (users, approvals) with agents and skills in a real
    configuration repository, so an approved proposal is a real commit. Agents:
    `general` (switched on), `memory` (left at the default: off), `writer`; skill
    `message-style`, given to `writer`."""

    def __init__(self, tmp_path: Path, max_open: int = 5) -> None:
        self.core = World()
        self.repo = RepoWorld(tmp_path)
        self.config = SkillProposalsConfig(max_open=max_open)
        self.agents = AgentCatalog(self.repo.agents, OpenAudience())
        self.skills = SkillCatalog(self.repo.skills)
        store = InMemoryDocumentStore()
        self.proposals: Collection[SkillProposal] = Collection(
            CollectionDefinition(name="skill-proposals", entity=SkillProposal), store
        )
        self.variables: Collection[Variable] = Collection(
            CollectionDefinition(name="variables", entity=Variable), store
        )
        self.box = SecretBox(KEY)
        self.notifier = RecordingNotifier()
        self.screen = ProposalScreen(
            [
                SecretPatternCheck(),
                StoredSecretCheck(
                    self.variables, VariableResolver(self.variables, self.box, tmp_path / "f")
                ),
                PersonalDataCheck(),
                KnownPeopleCheck(self.core.users),
            ]
        )
        self.preview = SkillProposalPreview(self.skills, self.agents)
        self.proposer = SkillProposer(
            skills=self.skills,
            agents=self.agents,
            proposals=self.proposals,
            open_proposals=OpenSkillProposals(
                self.proposals,
                self.core.approvals,
                self.core.approval_service,
                lambda: self.config,
                self.core.clock,
            ),
            screen=self.screen,
            preview=self.preview,
            approvals=self.core.approval_service,
            notifier=self.notifier,
            config=lambda: self.config,
            clock=self.core.clock,
            ids=self.core.ids,
        )
        self.applier = SkillProposalApplier(
            proposals=self.proposals,
            skills=self.skills,
            agents=self.agents,
            store=self.repo.store,
            users=self.core.users,
            notifier=self.notifier,
            clock=self.core.clock,
        )
        self.switch = SkillProposalSwitch()
        self.binding = ChannelBinding(channel="fake", address="bob", thread="t")

    async def setup(self) -> "ProposalWorld":
        await self.core.setup()
        self.repo.repo.init()
        for agent in (
            Agent(id="general", description="Anything.", prompt="Help.\n", propose_skills=True),
            Agent(id="memory", description="Memories.", prompt="Remember.\n"),
            Agent(
                id="writer",
                description="Writes.",
                prompt="Write.\n",
                skills=["message-style"],
            ),
        ):
            await self.repo.agents.put(agent)
        await self.repo.skills.put(
            Skill(id="message-style", description="The voice.", content="Be brief.\n")
        )
        return self

    async def propose(self, agent: str | None = "general", **fields: object) -> str:
        request = SkillProposalRequest.model_validate(
            {
                "name": "monthly-expenses",
                "description": "Summing a month of expenses by category.",
                "content": METHOD,
                "agents": ["general"],
                "reason": "Took four tries to find the right query; this is the one that worked.",
                **fields,
            }
        )
        return await self.proposer.propose(
            request, agent, self.core.bob, "conversation", self.binding
        )
