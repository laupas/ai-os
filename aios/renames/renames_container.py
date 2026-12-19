from dependency_injector import containers, providers

from aios.config.config_yaml_editor import ConfigYamlEditor
from aios.renames.agent_references import AgentReferences
from aios.renames.connector_state_references import ConnectorStateReferences
from aios.renames.conversation_references import ConversationReferences
from aios.renames.embed_references import EmbedReferences
from aios.renames.goal_references import GoalReferences
from aios.renames.knowledge_references import KnowledgeReferences
from aios.renames.permission_references import PermissionReferences
from aios.renames.rename_kind import RenameKind
from aios.renames.rename_service import RenameService
from aios.renames.run_references import RunReferences
from aios.renames.storage_references import StorageReferences
from aios.renames.store_references import StoreReferences
from aios.renames.token_references import TokenReferences
from aios.renames.trigger_references import TriggerReferences
from aios.renames.trigger_run_references import TriggerRunReferences
from aios.renames.workflow_references import WorkflowReferences


class RenamesContainer(containers.DeclarativeContainer):
    """Renaming. A new place that refers to things by name is a `RenamePart` here
    and an entry in `parts`."""

    store = providers.Dependency()
    agents = providers.Dependency()
    skills = providers.Dependency()
    connectors = providers.Dependency()
    webhooks = providers.Dependency()
    workflows = providers.Dependency()
    workflow_samples = providers.Dependency()
    workflow_runs = providers.Dependency()
    triggers = providers.Dependency()
    trigger_runs = providers.Dependency()
    goals = providers.Dependency()
    embeds = providers.Dependency()
    conversations = providers.Dependency()
    tokens = providers.Dependency()
    installs = providers.Dependency()
    aios_yaml = providers.Dependency()
    state_root = providers.Dependency()
    knowledge = providers.Dependency()
    knowledge_data = providers.Dependency()
    storages = providers.Dependency()
    storage_data = providers.Dependency()
    storage_triggers = providers.Dependency(default=None)

    service = providers.Singleton(
        RenameService,
        store=store,
        collections=providers.Dict(
            {
                RenameKind.AGENT: agents,
                RenameKind.SKILL: skills,
                RenameKind.CONNECTOR: connectors,
                RenameKind.WEBHOOK: webhooks,
                RenameKind.WORKFLOW: workflows,
                RenameKind.TRIGGER: triggers,
                RenameKind.KNOWLEDGE: knowledge,
                RenameKind.STORAGE: storages,
            }
        ),
        parts=providers.List(
            providers.Singleton(WorkflowReferences, workflows=workflows, samples=workflow_samples),
            providers.Singleton(RunReferences, runs=workflow_runs),
            providers.Singleton(TriggerReferences, triggers=triggers),
            providers.Singleton(TriggerRunReferences, runs=trigger_runs),
            providers.Singleton(AgentReferences, agents=agents),
            providers.Singleton(GoalReferences, goals=goals),
            providers.Singleton(EmbedReferences, embeds=embeds),
            providers.Singleton(KnowledgeReferences, collections=knowledge, data=knowledge_data),
            providers.Singleton(
                StorageReferences,
                storages=storages,
                collections=knowledge,
                data=storage_data,
                triggers=storage_triggers,
            ),
            providers.Singleton(ConversationReferences, conversations=conversations),
            providers.Singleton(
                PermissionReferences, config=aios_yaml, editor=providers.Singleton(ConfigYamlEditor)
            ),
            providers.Singleton(StoreReferences, installs=installs),
            providers.Singleton(TokenReferences, tokens=tokens),
            providers.Singleton(ConnectorStateReferences, state_root=state_root),
        ),
    )
