from dependency_injector import containers, providers

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_catalog import SkillCatalog
from aios.agents.skill_proposal_switch import SkillProposalSwitch
from aios.skill_proposals.known_people_check import KnownPeopleCheck
from aios.skill_proposals.owner_skill_proposal_notifier import OwnerSkillProposalNotifier
from aios.skill_proposals.personal_data_check import PersonalDataCheck
from aios.skill_proposals.proposal_screen import ProposalScreen
from aios.skill_proposals.secret_pattern_check import SecretPatternCheck
from aios.skill_proposals.skill_proposal_applier import SkillProposalApplier
from aios.skill_proposals.skill_proposal_preview import SkillProposalPreview
from aios.skill_proposals.stored_secret_check import StoredSecretCheck


class SkillProposalsContainer(containers.DeclarativeContainer):
    """Skills agents propose. Built before the approvals, which hand the answers to
    `applier`; the proposer itself needs the approval service, so it is wired with
    its tool (`ToolsContainer`) from the parts here."""

    proposals = providers.Dependency()
    agents = providers.Dependency()  # the collection
    skills = providers.Dependency()  # the collection
    audience = providers.Dependency()
    users = providers.Dependency()
    variables = providers.Dependency()
    resolver = providers.Dependency()
    channels = providers.Dependency()  # the channel directory, for owner notices
    config_store = providers.Dependency()
    clock = providers.Dependency()

    switch = providers.Singleton(SkillProposalSwitch)
    agent_catalog = providers.Singleton(AgentCatalog, agents=agents, audience=audience)
    skill_catalog = providers.Singleton(SkillCatalog, skills=skills)
    notifier = providers.Singleton(OwnerSkillProposalNotifier, users=users, channels=channels)
    screen = providers.Singleton(
        ProposalScreen,
        checks=providers.List(
            providers.Singleton(SecretPatternCheck),
            providers.Singleton(StoredSecretCheck, variables=variables, resolver=resolver),
            providers.Singleton(PersonalDataCheck),
            providers.Singleton(KnownPeopleCheck, users=users),
        ),
    )
    preview = providers.Singleton(SkillProposalPreview, skills=skill_catalog, agents=agent_catalog)
    applier = providers.Singleton(
        SkillProposalApplier,
        proposals=proposals,
        skills=skill_catalog,
        agents=agent_catalog,
        store=config_store,
        users=users,
        notifier=notifier,
        clock=clock,
    )
