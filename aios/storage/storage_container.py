from dependency_injector import containers, providers

from aios.audit.audit_policy import AuditPolicy
from aios.audit.audit_trail import AuditTrail
from aios.audit.audited_document_store import AuditedDocumentStore
from aios.config_repo.front_matter_layout import FrontMatterLayout
from aios.config_repo.git_document_store import GitDocumentStore
from aios.config_repo.git_repository import GitRepository
from aios.config_repo.yaml_layout import YamlLayout
from aios.entities.agents.agent import Agent
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.budgets.budget_extension import BudgetExtension
from aios.entities.budgets.budget_notice import BudgetNotice
from aios.entities.connectors.connector import Connector
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.conversations.conversation import Conversation
from aios.entities.embeds.embed import Embed
from aios.entities.git.git_remote import GitRemote
from aios.entities.goals.goal import Goal
from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.mail.held_mail import HeldMail
from aios.entities.mail.mail_approval_token import MailApprovalToken
from aios.entities.mail.mail_record import MailRecord
from aios.entities.mail.mail_route import MailRoute
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_version import MemoryVersion
from aios.entities.runners.remote_session import RemoteSession
from aios.entities.runners.runner import Runner
from aios.entities.skill_proposals.skill_proposal import SkillProposal
from aios.entities.skills.skill import Skill
from aios.entities.storages.storage import Storage
from aios.entities.tokens.api_token import ApiToken
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.users.appearance import Appearance
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.right_activation import RightActivation
from aios.entities.users.role import Role
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.entities.users.web_passkey import WebPasskey
from aios.entities.users.web_password import WebPassword
from aios.entities.users.web_session import WebSession
from aios.entities.users.web_totp import WebTotp
from aios.entities.variables.variable import Variable
from aios.entities.webhooks.webhook_destination import WebhookDestination
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.entities.workflows.workflow_samples import WorkflowSamples
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.json_file_document_store import JsonFileDocumentStore
from aios.storage.jsonl_append_log import JsonlAppendLog


class StorageContainer(containers.DeclarativeContainer):
    """Stores and collections. A new kind of stored data is one definition and one
    collection provider here, plus an entry in `registry`.

    Configuration (agents, skills, connectors, triggers, roles, webhooks, embeds,
    runners, knowledge collections, storages) is kept as
    files in the git repository `config_dir`; everything else as JSON documents in `data_dir`.
    """

    data_dir = providers.Dependency()
    config_dir = providers.Dependency()
    clock = providers.Dependency()

    document_store = providers.Singleton(JsonFileDocumentStore, root=data_dir)
    append_log = providers.Singleton(JsonlAppendLog, root=data_dir)
    audit_trail = providers.Singleton(AuditTrail, log=append_log, clock=clock)
    # Settings kept in the data dir. Those in the configuration repository need no
    # entry: their git history is the record (`ConfigHistory`).
    settings_store = providers.Singleton(
        AuditedDocumentStore,
        inner=document_store,
        trail=audit_trail,
        policies=providers.Dict(
            users=providers.Object(AuditPolicy(show_values=True)),
            variables=providers.Object(
                AuditPolicy(ignored_fields=frozenset({"updated_at", "updated_by"}))
            ),
            **{
                # Field names only: who changed whose password, never the hash.
                "web-passwords": providers.Object(AuditPolicy()),
                # Field names only: who set up or removed whose app, never the secret.
                "web-totps": providers.Object(AuditPolicy(ignored_fields=frozenset({"last_step"}))),
                # Who added or removed which passkey; using one is no change worth a line.
                "web-passkeys": providers.Object(
                    AuditPolicy(
                        ignored_fields=frozenset({"sign_count", "last_used_at", "backed_up"})
                    )
                ),
                # Who granted how much more of which budget, and why: no secret.
                "budget-extensions": providers.Object(AuditPolicy(show_values=True)),
                # Who changed a goal's state, title, due date or owner, with values: no
                # secret. Its log and follow-up times change by themselves.
                "goals": providers.Object(
                    AuditPolicy(
                        show_values=True,
                        ignored_fields=frozenset(
                            {
                                "log",
                                "updated_at",
                                "ended_at",
                                "next_check_at",
                                "overdue_noticed_at",
                            }
                        ),
                    )
                ),
                # Who switched on which powerful rights, until when and why: no secret.
                "right-activations": providers.Object(AuditPolicy(show_values=True)),
                "git-remotes": providers.Object(
                    AuditPolicy(ignored_fields=frozenset({"updated_at", "updated_by"}))
                ),
                # A renewal changes only the tokens, and every save seals the
                # secrets afresh, so their ciphertext changes without them.
                # Signing in again changes `signed_in_at` and is recorded.
                "connector-tokens": providers.Object(
                    AuditPolicy(
                        ignored_fields=frozenset(
                            {
                                "access_token",
                                "refresh_token",
                                "client_secret",
                                "expires_at",
                                "issued_at",
                                "encrypted",
                            }
                        )
                    )
                ),
            },
        ),
    )
    config_repo = providers.Singleton(GitRepository, root=config_dir)
    config_store = providers.Singleton(
        GitDocumentStore,
        repo=config_repo,
        layouts=providers.Dict(
            agents=providers.Singleton(FrontMatterLayout, "agents/{id}.md", "prompt"),
            skills=providers.Singleton(
                FrontMatterLayout, "skills/{id}/SKILL.md", "content", name_in_head=True
            ),
            connectors=providers.Singleton(YamlLayout, "connectors"),
            roles=providers.Singleton(YamlLayout, "roles"),
            groups=providers.Singleton(YamlLayout, "groups"),
            teams=providers.Singleton(YamlLayout, "teams"),
            triggers=providers.Singleton(YamlLayout, "triggers"),
            webhooks=providers.Singleton(YamlLayout, "webhooks"),
            embeds=providers.Singleton(YamlLayout, "embeds"),
            workflows=providers.Singleton(YamlLayout, "workflows"),
            runners=providers.Singleton(YamlLayout, "runners"),
            knowledge=providers.Singleton(YamlLayout, "knowledge"),
            storages=providers.Singleton(YamlLayout, "storages"),
            **{
                "mail-routes": providers.Singleton(YamlLayout, "mail-routes"),
                "approval-rules": providers.Singleton(YamlLayout, "approval-rules"),
            },
        ),
        state=document_store,
        runtime_fields={
            "triggers": ["last_fired_at"],
            # What a runner's joining sets is its computer's, not configuration:
            # it stays in the data dir, and a runner that never joined on this
            # installation has none of it. Its tokens are `ApiTokens`.
            "runners": ["public_key", "joined_at"],
        },
    )
    # Those whose access `permissions` may set (`data:<name>`), checked per call
    # (`PermissionSettings`); their own access is the default.
    collection_overrides = providers.Singleton(ConfigurableCollections)

    users_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="users",
                entity=User,
                agent_access=AgentAccess.WRITE,
                write_permission=Permission.MANAGE_PEOPLE,
            )
        )
    )
    # Older form of groups, read once to turn them into groups (`GroupsMigration`).
    roles_definition = providers.Singleton(
        CollectionDefinition, name="roles", entity=Role, agent_access=AgentAccess.NONE
    )
    groups_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="groups",
                entity=Group,
                agent_access=AgentAccess.WRITE,
                write_permission=Permission.MANAGE_PEOPLE,
            )
        )
    )
    # Only `manage_teams` manages teams; an agent may read them, to know who is in one.
    teams_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="teams",
                entity=Team,
                agent_access=AgentAccess.READ,
                write_permission=Permission.MANAGE_TEAMS,
            )
        )
    )
    conversations_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="conversations",
                entity=Conversation,
                agent_access=AgentAccess.READ,
                owner_field="participants",
                team_field="team_ids",
            )
        )
    )
    approvals_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(name="approvals", entity=Approval, agent_access=AgentAccess.READ)
        )
    )

    memories_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="memories",
                entity=Memory,
                agent_access=AgentAccess.WRITE,
                agent_writes_need_approval=False,
                write_permission=Permission.MANAGE_SHARED_MEMORIES,
                owner_field="user_id",
                team_field="team_id",
            )
        )
    )
    triggers_definition = providers.Singleton(
        collection_overrides.provided.apply.call(
            CollectionDefinition(
                name="triggers",
                former_names=frozenset({"schedules"}),
                entity=Trigger,
                name_pattern=Trigger.NAME,
                agent_access=AgentAccess.WRITE,
            )
        )
    )

    # Not through `collection_overrides`: an agent that could write these could grant itself
    # anything, so `permissions` in aios.yaml cannot open them.
    agents_definition = providers.Singleton(
        CollectionDefinition, name="agents", entity=Agent, agent_access=AgentAccess.NONE
    )
    skills_definition = providers.Singleton(
        CollectionDefinition, name="skills", entity=Skill, agent_access=AgentAccess.NONE
    )
    # Skills agents proposed, until an administrator decides: not configuration
    # yet, and closed to agents, which could otherwise approve their own.
    skill_proposals_definition = providers.Singleton(
        CollectionDefinition,
        name="skill-proposals",
        entity=SkillProposal,
        agent_access=AgentAccess.NONE,
    )
    # Secrets: in the data dir, never in the configuration repository.
    connector_tokens_definition = providers.Singleton(
        CollectionDefinition,
        name="connector-tokens",
        entity=ConnectorToken,
        agent_access=AgentAccess.NONE,
    )
    git_remotes_definition = providers.Singleton(
        CollectionDefinition, name="git-remotes", entity=GitRemote, agent_access=AgentAccess.NONE
    )
    variables_definition = providers.Singleton(
        CollectionDefinition, name="variables", entity=Variable, agent_access=AgentAccess.NONE
    )
    web_passwords_definition = providers.Singleton(
        CollectionDefinition,
        name="web-passwords",
        entity=WebPassword,
        agent_access=AgentAccess.NONE,
    )
    # Authenticator apps for the password login's second step: the secret encrypted,
    # recovery codes hashed.
    web_totps_definition = providers.Singleton(
        CollectionDefinition,
        name="web-totps",
        entity=WebTotp,
        agent_access=AgentAccess.NONE,
    )
    # Passkeys: only their public keys.
    web_passkeys_definition = providers.Singleton(
        CollectionDefinition,
        name="web-passkeys",
        entity=WebPasskey,
        agent_access=AgentAccess.NONE,
    )
    # Signed-in browsers: only token hashes, in the data dir. Not in the audit
    # trail, or every few minutes of use would be a change.
    web_sessions_definition = providers.Singleton(
        CollectionDefinition,
        name="web-sessions",
        entity=WebSession,
        agent_access=AgentAccess.NONE,
    )
    # Tokens of programs, runners and embedded chats (`ApiTokens`): only hashes, in
    # the data dir. Not in the audit trail, or every visitor of an anonymous embed
    # and every use would be a change; the routes that make one for a person record it.
    api_tokens_definition = providers.Singleton(
        CollectionDefinition,
        name="api-tokens",
        entity=ApiToken,
        agent_access=AgentAccess.NONE,
    )
    # Each user's look of the console. Not in the audit trail: a colour is no setting.
    appearances_definition = providers.Singleton(
        CollectionDefinition,
        name="appearances",
        entity=Appearance,
        agent_access=AgentAccess.NONE,
    )
    connectors_definition = providers.Singleton(
        CollectionDefinition, name="connectors", entity=Connector, agent_access=AgentAccess.NONE
    )
    # A runner runs agents with ai-os's Claude credentials: an agent that could
    # write one could send them anywhere. In the data dir: its token hash and key
    # are no configuration.
    runners_definition = providers.Singleton(
        CollectionDefinition, name="runners", entity=Runner, agent_access=AgentAccess.NONE
    )
    remote_sessions_definition = providers.Singleton(
        CollectionDefinition,
        name="remote-sessions",
        entity=RemoteSession,
        agent_access=AgentAccess.NONE,
    )
    # An agent that could write a destination could send anything anywhere, with
    # any Variable in its headers.
    webhooks_definition = providers.Singleton(
        CollectionDefinition,
        name="webhooks",
        entity=WebhookDestination,
        agent_access=AgentAccess.NONE,
    )

    # A workflow runs agents and posts webhooks with the rights of whoever starts
    # it: an agent that could write one could make others' runs do its bidding.
    workflows_definition = providers.Singleton(
        CollectionDefinition, name="workflows", entity=Workflow, agent_access=AgentAccess.NONE
    )
    # Runs hold what their steps were given and answered: data, not configuration.
    workflow_runs_definition = providers.Singleton(
        CollectionDefinition,
        name="workflow-runs",
        entity=WorkflowRun,
        agent_access=AgentAccess.NONE,
    )

    # A trigger's history: what happened, in the data dir; config holds the trigger.
    trigger_runs_definition = providers.Singleton(
        CollectionDefinition,
        name="trigger-runs",
        entity=TriggerRun,
        agent_access=AgentAccess.NONE,
    )

    # Goals ai-os follows across days; audited. No agent reaches them but through the
    # goal tools, which decide who may (`GoalAccess`).
    goals_definition = providers.Singleton(
        CollectionDefinition,
        name="goals",
        entity=Goal,
        agent_access=AgentAccess.NONE,
    )
    # "Allow from now on": a question an approver lifted for calls like it. No agent
    # reads or writes them: an agent that could would allow itself anything.
    allow_rules_definition = providers.Singleton(
        CollectionDefinition,
        name="approval-rules",
        entity=AllowRule,
        agent_access=AgentAccess.NONE,
    )
    # Which approvals were offered together as one "approve all".
    approval_batches_definition = providers.Singleton(
        CollectionDefinition,
        name="approval-batches",
        entity=ApprovalBatch,
        agent_access=AgentAccess.NONE,
    )
    # Powerful rights switched on for a while (like PIM); audited, never an agent's.
    right_activations_definition = providers.Singleton(
        CollectionDefinition,
        name="right-activations",
        entity=RightActivation,
        agent_access=AgentAccess.NONE,
    )

    # One-off extensions of a budget, granted in the console; audited.
    budget_extensions_definition = providers.Singleton(
        CollectionDefinition,
        name="budget-extensions",
        entity=BudgetExtension,
        agent_access=AgentAccess.NONE,
    )
    # Which budget warnings were told this period, so each is told once.
    budget_notices_definition = providers.Singleton(
        CollectionDefinition,
        name="budget-notices",
        entity=BudgetNotice,
        agent_access=AgentAccess.NONE,
    )

    # Memory consolidation's record and the previous versions it keeps for undoing:
    # no agent reads or rewrites them, least of all the pass that wrote them.
    memory_versions_definition = providers.Singleton(
        CollectionDefinition,
        name="memory-versions",
        entity=MemoryVersion,
        agent_access=AgentAccess.NONE,
    )
    memory_consolidations_definition = providers.Singleton(
        CollectionDefinition,
        name="memory-consolidations",
        entity=ConsolidationPass,
        agent_access=AgentAccess.NONE,
    )

    # Example data for the editor: real answers, so in the data dir.
    workflow_samples_definition = providers.Singleton(
        CollectionDefinition,
        name="workflow-samples",
        entity=WorkflowSamples,
        agent_access=AgentAccess.NONE,
    )

    # A mail route decides which agent or workflow outside mail reaches, and as
    # whom: configuration for administrators only.
    mail_routes_definition = providers.Singleton(
        CollectionDefinition, name="mail-routes", entity=MailRoute, agent_access=AgentAccess.NONE
    )
    # Which Message-ID belongs to which conversation: runtime, in the data dir.
    mail_records_definition = providers.Singleton(
        CollectionDefinition, name="mail-records", entity=MailRecord, agent_access=AgentAccess.NONE
    )
    # Mail kept back for an administrator; it may hold anything a stranger sent.
    held_mails_definition = providers.Singleton(
        CollectionDefinition, name="held-mails", entity=HeldMail, agent_access=AgentAccess.NONE
    )
    # The hashes of the secrets that let a mail reply answer an approval.
    mail_approval_tokens_definition = providers.Singleton(
        CollectionDefinition,
        name="mail-approval-tokens",
        entity=MailApprovalToken,
        agent_access=AgentAccess.NONE,
    )

    # An agent that could write an embedded chat could let another site frame it,
    # and choose who may use it with which agent.
    embeds_definition = providers.Singleton(
        CollectionDefinition, name="embeds", entity=Embed, agent_access=AgentAccess.NONE
    )
    # A knowledge collection names the agents that may search it and who for: an
    # agent that could write one could grant itself documents. Its index is
    # runtime data in `<data>/knowledge`, not a document of a collection.
    knowledge_definition = providers.Singleton(
        CollectionDefinition,
        name="knowledge",
        entity=KnowledgeCollection,
        agent_access=AgentAccess.NONE,
    )

    # A storage names who may read and change it and how far each agent reaches: an
    # agent that could write one could grant itself the files. The files are
    # runtime data in `<data>/storages`, not documents of a collection.
    storages_definition = providers.Singleton(
        CollectionDefinition, name="storages", entity=Storage, agent_access=AgentAccess.NONE
    )

    users = providers.Singleton(Collection, definition=users_definition, store=settings_store)
    memories = providers.Singleton(Collection, definition=memories_definition, store=document_store)
    memory_versions = providers.Singleton(
        Collection, definition=memory_versions_definition, store=document_store
    )
    memory_consolidations = providers.Singleton(
        Collection, definition=memory_consolidations_definition, store=document_store
    )
    triggers = providers.Singleton(Collection, definition=triggers_definition, store=config_store)
    agents = providers.Singleton(Collection, definition=agents_definition, store=config_store)
    skills = providers.Singleton(Collection, definition=skills_definition, store=config_store)
    connectors = providers.Singleton(
        Collection, definition=connectors_definition, store=config_store
    )
    roles = providers.Singleton(Collection, definition=roles_definition, store=config_store)
    groups = providers.Singleton(Collection, definition=groups_definition, store=config_store)
    teams = providers.Singleton(Collection, definition=teams_definition, store=config_store)
    webhooks = providers.Singleton(Collection, definition=webhooks_definition, store=config_store)
    embeds = providers.Singleton(Collection, definition=embeds_definition, store=config_store)
    knowledge = providers.Singleton(Collection, definition=knowledge_definition, store=config_store)
    storages = providers.Singleton(Collection, definition=storages_definition, store=config_store)
    mail_routes = providers.Singleton(
        Collection, definition=mail_routes_definition, store=config_store
    )
    mail_records = providers.Singleton(
        Collection, definition=mail_records_definition, store=document_store
    )
    held_mails = providers.Singleton(
        Collection, definition=held_mails_definition, store=document_store
    )
    mail_approval_tokens = providers.Singleton(
        Collection, definition=mail_approval_tokens_definition, store=document_store
    )
    workflows = providers.Singleton(Collection, definition=workflows_definition, store=config_store)
    workflow_runs = providers.Singleton(
        Collection, definition=workflow_runs_definition, store=document_store
    )
    trigger_runs = providers.Singleton(
        Collection, definition=trigger_runs_definition, store=document_store
    )
    budget_extensions = providers.Singleton(
        Collection, definition=budget_extensions_definition, store=settings_store
    )
    goals = providers.Singleton(Collection, definition=goals_definition, store=settings_store)
    budget_notices = providers.Singleton(
        Collection, definition=budget_notices_definition, store=document_store
    )
    workflow_samples = providers.Singleton(
        Collection, definition=workflow_samples_definition, store=document_store
    )
    variables = providers.Singleton(
        Collection, definition=variables_definition, store=settings_store
    )
    git_remotes = providers.Singleton(
        Collection, definition=git_remotes_definition, store=settings_store
    )
    connector_tokens = providers.Singleton(
        Collection, definition=connector_tokens_definition, store=settings_store
    )
    web_passwords = providers.Singleton(
        Collection, definition=web_passwords_definition, store=settings_store
    )
    web_totps = providers.Singleton(
        Collection, definition=web_totps_definition, store=settings_store
    )
    web_passkeys = providers.Singleton(
        Collection, definition=web_passkeys_definition, store=settings_store
    )
    web_sessions = providers.Singleton(
        Collection, definition=web_sessions_definition, store=document_store
    )
    api_tokens = providers.Singleton(
        Collection, definition=api_tokens_definition, store=document_store
    )
    appearances = providers.Singleton(
        Collection, definition=appearances_definition, store=document_store
    )
    conversations = providers.Singleton(
        Collection, definition=conversations_definition, store=document_store
    )
    approvals = providers.Singleton(
        Collection, definition=approvals_definition, store=document_store
    )
    skill_proposals = providers.Singleton(
        Collection, definition=skill_proposals_definition, store=document_store
    )
    allow_rules = providers.Singleton(
        Collection, definition=allow_rules_definition, store=config_store
    )
    approval_batches = providers.Singleton(
        Collection, definition=approval_batches_definition, store=document_store
    )
    right_activations = providers.Singleton(
        Collection, definition=right_activations_definition, store=settings_store
    )
    runners = providers.Singleton(Collection, definition=runners_definition, store=config_store)
    remote_sessions = providers.Singleton(
        Collection, definition=remote_sessions_definition, store=document_store
    )

    registry = providers.Singleton(
        CollectionRegistry,
        collections=providers.List(
            users,
            roles,
            groups,
            teams,
            conversations,
            approvals,
            memories,
            memory_versions,
            memory_consolidations,
            triggers,
            agents,
            skills,
            connectors,
            webhooks,
            embeds,
            knowledge,
            storages,
            workflows,
            workflow_runs,
            trigger_runs,
            goals,
            budget_extensions,
            budget_notices,
            workflow_samples,
            connector_tokens,
            variables,
            git_remotes,
            web_passwords,
            web_totps,
            web_passkeys,
            web_sessions,
            api_tokens,
            appearances,
            runners,
            remote_sessions,
            mail_routes,
            mail_records,
            held_mails,
            mail_approval_tokens,
            skill_proposals,
            allow_rules,
            approval_batches,
            right_activations,
        ),
    )
