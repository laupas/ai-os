from dependency_injector import containers, providers

from aios.cleanup.approval_cleanup import ApprovalCleanup
from aios.cleanup.audit_cleanup import AuditCleanup
from aios.cleanup.cleanup_job import CleanupJob
from aios.cleanup.cleanup_state_file import CleanupStateFile
from aios.cleanup.conversation_cleanup import ConversationCleanup
from aios.cleanup.goal_cleanup import GoalCleanup
from aios.cleanup.knowledge_cleanup import KnowledgeCleanup
from aios.cleanup.message_cleanup import MessageCleanup
from aios.cleanup.storage_cleanup import StorageCleanup
from aios.cleanup.transcript_cleanup import TranscriptCleanup
from aios.cleanup.trigger_run_cleanup import TriggerRunCleanup
from aios.cleanup.usage_cleanup import UsageCleanup
from aios.cleanup.workflow_run_cleanup import WorkflowRunCleanup


class CleanupContainer(containers.DeclarativeContainer):
    """The scheduled data cleanup. A new kind to clean is a `CleanupPart`, a field in
    `CleanupConfig`, and an entry in `parts`."""

    conversations = providers.Dependency()
    deleter = providers.Dependency()
    recorder = providers.Dependency()
    artifacts = providers.Dependency()
    images = providers.Dependency()
    approvals = providers.Dependency()
    workflow_runs = providers.Dependency()
    trigger_runs = providers.Dependency()
    goals = providers.Dependency()
    usage_log = providers.Dependency()
    append_log = providers.Dependency()
    audit_trail = providers.Dependency()
    clock = providers.Dependency()
    claude_dir = providers.Dependency()  # CLAUDE_CONFIG_DIR, or None
    state_file = providers.Dependency()  # the job's state
    config = providers.Dependency()  # a getter: `cleanup` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now
    knowledge = providers.Dependency()
    knowledge_paths = providers.Dependency()
    knowledge_remover = providers.Dependency()
    storages = providers.Dependency()
    storage_paths = providers.Dependency()
    storage_remover = providers.Dependency()

    # In this order: whole conversations first, so their messages are not pruned one
    # by one; the audit trail last.
    parts = providers.List(
        providers.Singleton(
            ConversationCleanup,
            conversations=conversations,
            deleter=deleter,
            approvals=approvals,
            runs=workflow_runs,
        ),
        providers.Singleton(
            MessageCleanup,
            conversations=conversations,
            recorder=recorder,
            artifacts=artifacts,
            images=images,
        ),
        providers.Singleton(WorkflowRunCleanup, runs=workflow_runs),
        providers.Singleton(TriggerRunCleanup, runs=trigger_runs),
        providers.Singleton(GoalCleanup, goals=goals, conversations=conversations),
        providers.Singleton(ApprovalCleanup, approvals=approvals),
        providers.Singleton(TranscriptCleanup, claude_dir=claude_dir),
        providers.Singleton(UsageCleanup, usage=usage_log),
        providers.Singleton(
            KnowledgeCleanup,
            collections=knowledge,
            paths=knowledge_paths,
            remover=knowledge_remover,
        ),
        providers.Singleton(
            StorageCleanup, storages=storages, paths=storage_paths, remover=storage_remover
        ),
        providers.Singleton(AuditCleanup, log=append_log),
    )
    job = providers.Singleton(
        CleanupJob,
        parts=parts,
        state=providers.Singleton(CleanupStateFile, path=state_file),
        trail=audit_trail,
        clock=clock,
        config=config,
        timezone=timezone,
    )
