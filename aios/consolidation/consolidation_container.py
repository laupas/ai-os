from dependency_injector import containers, providers

from aios.common.secret_scanner import SecretScanner
from aios.consolidation.consolidation_applier import ConsolidationApplier
from aios.consolidation.consolidation_approvers import ConsolidationApprovers
from aios.consolidation.consolidation_decider import ConsolidationDecider
from aios.consolidation.consolidation_input import ConsolidationInput
from aios.consolidation.consolidation_job import ConsolidationJob
from aios.consolidation.consolidation_plan_parser import ConsolidationPlanParser
from aios.consolidation.consolidation_preview import ConsolidationPreview
from aios.consolidation.consolidation_prompt import ConsolidationPrompt
from aios.consolidation.consolidation_retention import ConsolidationRetention
from aios.consolidation.consolidation_state_file import ConsolidationStateFile
from aios.consolidation.consolidation_summary import ConsolidationSummary
from aios.consolidation.consolidation_turn import ConsolidationTurn
from aios.consolidation.user_consolidation import UserConsolidation
from aios.conversations.thread_opener import ThreadOpener
from aios.workflows.run_places import RunPlaces


class ConsolidationContainer(containers.DeclarativeContainer):
    """Memory consolidation: the nightly job, and the applier and approver checks the
    console's decisions go through."""

    users = providers.Dependency()
    memories = providers.Dependency()
    versions = providers.Dependency()  # the memory-versions collection
    passes = providers.Dependency()  # the memory-consolidations collection
    conversations = providers.Dependency()
    recorder = providers.Dependency()
    resolver = providers.Dependency()
    deleter = providers.Dependency()
    turns = providers.Dependency()  # a `TurnAsker`
    channels = providers.Dependency()
    authorizer = providers.Dependency()
    audit_trail = providers.Dependency()
    clock = providers.Dependency()
    ids = providers.Dependency()
    public_url = providers.Dependency(default=None)
    state_file = providers.Dependency()
    config = providers.Dependency()  # a getter: `memory_consolidation` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now

    scanner = providers.Singleton(SecretScanner)
    approvers = providers.Singleton(
        ConsolidationApprovers, authorizer=authorizer, memories=memories
    )
    applier = providers.Singleton(
        ConsolidationApplier,
        memories=memories,
        versions=versions,
        passes=passes,
        trail=audit_trail,
        clock=clock,
        ids=ids,
    )
    preview = providers.Singleton(ConsolidationPreview, memories=memories, versions=versions)
    turn = providers.Singleton(
        ConsolidationTurn,
        conversations=conversations,
        places=providers.Singleton(RunPlaces, channels=channels),
        resolver=resolver,
        asker=turns,
        deleter=deleter,
    )
    consolidation = providers.Singleton(
        UserConsolidation,
        passes=passes,
        material=providers.Singleton(
            ConsolidationInput,
            conversations=conversations,
            recorder=recorder,
            memories=memories,
            users=users,
            scanner=scanner,
        ),
        prompt=providers.Singleton(ConsolidationPrompt),
        turn=turn,
        parser=providers.Singleton(ConsolidationPlanParser),
        decider=providers.Singleton(ConsolidationDecider, scanner=scanner, ids=ids),
        applier=applier,
        summary=providers.Singleton(
            ConsolidationSummary,
            threads=providers.Singleton(ThreadOpener, channels=channels),
            public_url=public_url,
        ),
        clock=clock,
        ids=ids,
    )
    job = providers.Singleton(
        ConsolidationJob,
        users=users,
        authorizer=authorizer,
        consolidation=consolidation,
        turn=turn,
        retention=providers.Singleton(ConsolidationRetention, passes=passes, versions=versions),
        state=providers.Singleton(ConsolidationStateFile, path=state_file),
        clock=clock,
        config=config,
        timezone=timezone,
    )
