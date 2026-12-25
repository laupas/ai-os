from dependency_injector import containers, providers

from aios.admission.admission_container import AdmissionContainer
from aios.agents.agents_container import AgentsContainer
from aios.agents.permissions_migration import PermissionsMigration
from aios.approvals.approval_policy_container import ApprovalPolicyContainer
from aios.approvals.approvals_container import ApprovalsContainer
from aios.approvals.visitor_approval_policy import VisitorApprovalPolicy
from aios.backup.backup_container import BackupContainer
from aios.bootstrap.application import Application
from aios.bootstrap.startup_notice import StartupNotice
from aios.budgets.budgeting_agent_engine import BudgetingAgentEngine
from aios.budgets.budgets_container import BudgetsContainer
from aios.channels.channels_container import ChannelsContainer
from aios.channels.mail.mail_container import MailContainer
from aios.channels.owner_notice import OwnerNotice
from aios.cleanup.cleanup_container import CleanupContainer
from aios.common.build_version import BuildVersion
from aios.common.common_container import CommonContainer
from aios.config.app_config_watcher import AppConfigWatcher
from aios.config.config_container import ConfigContainer
from aios.config_repo.config_repo_container import ConfigRepoContainer
from aios.config_repo.uncommitted_edits_watch import UncommittedEditsWatch
from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.connectors.connector_settings_migration import ConnectorSettingsMigration
from aios.connectors.connector_token_files import ConnectorTokenFiles
from aios.connectors.connector_tokens import SECRET_FIELDS
from aios.connectors.connectors_container import ConnectorsContainer
from aios.connectors.sign_in_links import SignInLinks
from aios.consolidation.consolidation_container import ConsolidationContainer
from aios.consolidation.consolidation_run_rule import ConsolidationRunRule
from aios.conversations.agent_starter_binding import AgentStarterBinding
from aios.conversations.background_agent_starter import BackgroundAgentStarter
from aios.conversations.conversations_container import ConversationsContainer
from aios.conversations.gateway_container import GatewayContainer
from aios.conversations.thread_opener import ThreadOpener
from aios.engine.engine_container import EngineContainer
from aios.goals.goals_container import GoalsContainer
from aios.imaging.imaging_container import ImagingContainer
from aios.knowledge.docx_extractor import DocxExtractor
from aios.knowledge.extractor_registry import ExtractorRegistry
from aios.knowledge.knowledge_container import KnowledgeContainer
from aios.knowledge.knowledge_storage_listener import KnowledgeStorageListener
from aios.knowledge.markdown_extractor import MarkdownExtractor
from aios.knowledge.pdf_extractor import PdfExtractor
from aios.knowledge.plain_text_extractor import PlainTextExtractor
from aios.logs.log_reader import LogReader
from aios.runners.remote_agents_binding import RemoteAgentsBinding
from aios.runners.runner_delegation import RunnerDelegation
from aios.runners.runners_container import RunnersContainer
from aios.skill_proposals.skill_proposals_container import SkillProposalsContainer
from aios.steering.steering_container import SteeringContainer
from aios.storage.storage_container import StorageContainer
from aios.storages.storage_links import StorageLinks
from aios.storages.storage_paths import StoragePaths
from aios.storages.storages_container import StoragesContainer
from aios.storages.sync.storage_sync_container import StorageSyncContainer
from aios.store.store_container import StoreContainer
from aios.synthesis.synthesis_container import SynthesisContainer
from aios.tokens.tokens_container import TokensContainer
from aios.tools.connector_input_binding import ConnectorInputBinding
from aios.tools.connector_input_fetcher import ConnectorInputFetcher
from aios.tools.tools_container import ToolsContainer
from aios.transcription.transcription_container import TranscriptionContainer
from aios.triggers.quiet_verdicts import QuietVerdicts
from aios.triggers.trigger_names_migration import TriggerNamesMigration
from aios.triggers.triggers_container import TriggersContainer
from aios.triggers.triggers_migration import TriggersMigration
from aios.updates.updates_container import UpdatesContainer
from aios.usage.usage_container import UsageContainer
from aios.users.access_lists_migration import AccessListsMigration
from aios.users.approval_rights_migration import ApprovalRightsMigration
from aios.users.groups_migration import GroupsMigration
from aios.users.permission_names_migration import PermissionNamesMigration
from aios.users.users_container import UsersContainer
from aios.variables.encrypted_fields import EncryptedFields
from aios.variables.variables_container import VariablesContainer
from aios.web.web_container import WebContainer
from aios.workflows.workflows_binding import WorkflowsBinding
from aios.workflows.workflows_container import WorkflowsContainer


class ApplicationContainer(containers.DeclarativeContainer):
    """Composes the domain containers. Order matters: each one only uses those above."""

    config = providers.Container(ConfigContainer)
    common = providers.Container(CommonContainer)
    app_config = config.app_config

    storage = providers.Container(
        StorageContainer,
        data_dir=config.settings.provided.data_dir,
        config_dir=config.settings.provided.config_dir.call(),
        clock=common.clock,
    )
    users = providers.Container(
        UsersContainer,
        users=storage.users,
        activations=storage.right_activations,
        clock=common.clock,
        groups=storage.groups,
        owner=app_config.provided.owner,
        ids=common.ids,
        language=config.language,
    )
    variables = providers.Container(
        VariablesContainer,
        variables=storage.variables,
        settings=config.settings,
        clock=common.clock,
        audit_trail=storage.audit_trail,
        # Every stored secret, so a new key reaches all of them.
        encrypted=providers.List(
            providers.Singleton(
                EncryptedFields,
                collection=storage.variables,
                fields=("value",),
                label="variable",
                applies=lambda variable: variable.secret,
            ),
            providers.Singleton(
                EncryptedFields,
                collection=storage.connector_tokens,
                fields=SECRET_FIELDS,
                label="connector sign-in",
                applies=lambda token: token.encrypted,
            ),
            providers.Singleton(
                EncryptedFields,
                collection=storage.git_remotes,
                fields=("token", "private_key"),
                label="configuration remote",
            ),
            providers.Singleton(
                EncryptedFields,
                collection=storage.web_totps,
                fields=("secret",),
                label="authenticator app",
            ),
        ),
    )
    backup = providers.Container(
        BackupContainer,
        settings=config.settings,
        box=variables.box,
        clock=common.clock,
        audit_trail=storage.audit_trail,
    )
    transcription = providers.Container(
        TranscriptionContainer,
        resolver=variables.resolver,
        data_dir=config.settings.provided.data_dir,
    )
    synthesis = providers.Container(
        SynthesisContainer,
        resolver=variables.resolver,
        transcription_settings=transcription.settings,
    )
    imaging = providers.Container(
        ImagingContainer,
        resolver=variables.resolver,
        data_dir=config.settings.provided.data_dir,
    )
    # Shared by storages and knowledge: where the storages' files are, how a person opens
    # one, and the readers of documents (a new kind is a `TextExtractor` here).
    storage_paths = providers.Singleton(
        StoragePaths, root=providers.Callable(lambda s: s.storages_dir(), config.settings)
    )
    storage_links = providers.Singleton(StorageLinks, public_url=app_config.provided.web.public_url)
    extractors = providers.Singleton(
        ExtractorRegistry,
        extractors=providers.List(
            providers.Singleton(PdfExtractor),
            providers.Singleton(DocxExtractor),
            providers.Singleton(MarkdownExtractor),
            providers.Singleton(PlainTextExtractor),
        ),
    )
    knowledge = providers.Container(
        KnowledgeContainer,
        collections=storage.knowledge,
        embeds=storage.embeds,
        conversations=storage.conversations,
        audience=users.audience,
        resolver=variables.resolver,
        data_dir=config.settings.provided.data_dir,
        # Never a source: ai-os's own data and code, the decrypted variables and
        # the Claude CLI's sign-ins, as for the file tools.
        protected_dirs=providers.Callable(
            lambda s: s.protected_dirs(),
            config.settings,
        ),
        clock=common.clock,
        config=providers.Callable(lambda live: lambda: live.current().knowledge, config.live),
        timezone=config.timezone,
        agent_config=config.agent,
        repo_dir=config.settings.provided.repo_dir,
        storages=storage.storages,
        storage_paths=storage_paths,
        storage_links=storage_links,
        extractors=extractors,
    )
    storages = providers.Container(
        StoragesContainer,
        storages=storage.storages,
        conversations=storage.conversations,
        audience=users.audience,
        clock=common.clock,
        config=providers.Callable(lambda live: lambda: live.current().storages, config.live),
        paths=storage_paths,
        extractors=extractors,
        listeners=providers.List(
            providers.Singleton(
                KnowledgeStorageListener, collections=storage.knowledge, job=knowledge.job
            )
        ),
    )
    channels = providers.Container(
        ChannelsContainer,
        config=app_config.provided.channels,
        resolver=variables.resolver,
        transcriber=transcription.transcriber,
        voice_gate=users.voice_gate,
        ids=common.ids,
        icons=config.icons,
        users=storage.users,
        authorizer=users.authorizer,
        clock=common.clock,
        mail_config=config.mail,
        mail_records=storage.mail_records,
        mail_approval_tokens=storage.mail_approval_tokens,
        held_mails=storage.held_mails,
        approvals=storage.approvals,
        data_dir=config.settings.provided.data_dir,
    )
    # Before the approvals: they hand the answers to its applier.
    skill_proposals = providers.Container(
        SkillProposalsContainer,
        proposals=storage.skill_proposals,
        agents=storage.agents,
        skills=storage.skills,
        audience=users.audience,
        users=storage.users,
        variables=storage.variables,
        resolver=variables.resolver,
        channels=channels.directory,
        config_store=storage.config_store,
        clock=common.clock,
    )
    approvals = providers.Container(
        ApprovalsContainer,
        approvals=storage.approvals,
        users=storage.users,
        authorizer=users.authorizer,
        presenters=channels.directory,
        clock=common.clock,
        ids=common.ids,
        approval_config=config.approval,
        permissions_config=config.permissions,
        configurable_collections=storage.collection_overrides,
        conversations=storage.conversations,
        observers=providers.List(channels.web_hub),
        listeners=providers.List(skill_proposals.applier),
        agents=storage.agents,
        allow_rule_store=storage.allow_rules,
        batches=storage.approval_batches,
        audit_trail=storage.audit_trail,
        commit=storage.config_store.provided.batch,
    )
    conversations = providers.Container(
        ConversationsContainer,
        conversations=storage.conversations,
        append_log=storage.append_log,
        clock=common.clock,
        ids=common.ids,
        observers=providers.List(channels.web_hub),
        document_store=storage.document_store,
        presenters=channels.directory,
        public_url=app_config.provided.web.public_url,
    )
    steering = providers.Container(SteeringContainer)
    owner_notice = providers.Singleton(
        OwnerNotice, users=storage.users, channels=channels.directory
    )
    goals = providers.Container(
        GoalsContainer,
        goals=storage.goals,
        conversations=storage.conversations,
        workflow_runs=storage.workflow_runs,
        resolver=conversations.resolver,
        users=storage.users,
        teams=storage.teams,
        authorizer=users.authorizer,
        trigger_runs=storage.trigger_runs,
        channels=channels.directory,
        clock=common.clock,
        ids=common.ids,
        config=config.goals,
        timezone=config.timezone,
        public_url=app_config.provided.web.public_url,
    )
    budgets = providers.Container(
        BudgetsContainer,
        config=config.budgets,
        agent_config=config.agent,
        append_log=storage.append_log,
        users=storage.users,
        extensions_collection=storage.budget_extensions,
        notices=storage.budget_notices,
        channels=channels.directory,
        owners=owner_notice,
        languages=users.user_language,
        clock=common.clock,
        ids=common.ids,
        timezone=config.timezone,
    )
    log_reader = providers.Singleton(LogReader, log_file=config.settings.provided.log_file.call())
    # Code connectors belong to the installation: they are in its configuration
    # repository, never in ai-os itself.
    code_roots = providers.List(
        providers.Callable(lambda s: s.config_dir() / "code", config.settings),
    )
    # A quiet trigger run's verdict, from `nothing_to_report` to the run.
    quiet_verdicts = providers.Singleton(QuietVerdicts)
    tools = providers.Container(
        ToolsContainer,
        quiet_verdicts=quiet_verdicts,
        users=storage.users,
        languages=users.user_language,
        teams=storage.teams,
        authorizer=users.authorizer,
        senders=channels.senders,
        webhooks=storage.webhooks,
        webhook_poster=channels.webhook_poster,
        recorder=conversations.recorder,
        opener=conversations.opener,
        conversations=storage.conversations,
        approvals=approvals.service,
        registry=storage.registry,
        ids=common.ids,
        clock=common.clock,
        log_reader=log_reader,
        agents=storage.agents,
        audience=users.audience,
        skills=storage.skills,
        connectors=storage.connectors,
        secret_extractor=variables.extractor,
        code_library=providers.Singleton(CodeConnectorLibrary, roots=code_roots),
        artifact_publisher=conversations.publisher,
        conversation_files=conversations.files,
        image_generator=imaging.generator,
        image_settings=imaging.settings,
        image_prices=budgets.image_prices,
        service_charges=budgets.service_charges,
        spend_check=budgets.spend_check,
        permissions=approvals.permissions,
        workflows=storage.workflows,
        ai_notice=config.ai_notice,
        python_config=config.python,
        wasi_python=config.settings.provided.wasi_python,
        approval_store=storage.approvals,
        skill_proposals=storage.skill_proposals,
        skill_proposals_config=config.skill_proposals,
        skill_proposal_switch=skill_proposals.switch,
        skill_proposal_screen=skill_proposals.screen,
        skill_proposal_preview=skill_proposals.preview,
        skill_proposal_notifier=skill_proposals.notifier,
        knowledge_access=knowledge.access,
        knowledge_search=knowledge.search,
        storage_access=storages.access,
        storage_files=storages.files,
        storage_reader=storages.reader,
        storage_links=storage_links,
        artifact_store=conversations.artifacts,
        goals=storage.goals,
        goal_book=goals.book,
        goal_access=goals.access,
        goal_owners=goals.owners,
        goal_text=goals.text,
        goal_runs=goals.run_log,
        allow_rules=approvals.allow_rules,
        allow_rule_uses=approvals.allow_rule_uses,
    )
    connectors = providers.Container(
        ConnectorsContainer,
        expander=variables.resolver,
        connectors=storage.connectors,
        tokens=storage.connector_tokens,
        builtin_tools=tools.server.provided.tool_names.call(),
        clock=common.clock,
        box=variables.box,
        code_roots=code_roots,
        state_root=providers.Callable(lambda s: s.data_dir / "connector-state", config.settings),
        timezone=config.timezone,
        tools_file=providers.Callable(
            lambda s: s.data_dir / "connector-tools.json", config.settings
        ),
        tool_approvals=approvals.permissions,
        allow_rules=approvals.allow_rules,
        allow_rule_uses=approvals.allow_rule_uses,
        token_files=providers.Singleton(
            ConnectorTokenFiles,
            directory=providers.Callable(
                lambda s: s.variable_files_dir() / "connector-tokens", config.settings
            ),
        ),
    )
    storage_sync = providers.Container(
        StorageSyncContainer,
        storages=storage.storages,
        files=storages.files,
        paths=storage_paths,
        connectors=connectors.catalog,
        connector_authorizer=connectors.authorizer,
        clock=common.clock,
    )
    agents = providers.Container(
        AgentsContainer,
        agents=storage.agents,
        skills=storage.skills,
        connectors=connectors.catalog,
        audience=users.audience,
    )
    approval_policy = providers.Container(
        ApprovalPolicyContainer,
        tool_approvals=approvals.permissions,
        files_config=config.files,
        # ai-os's own data and code, the decrypted variables, and the Claude CLI's
        # sign-ins: never reachable by the file tools, whatever aios.yaml says.
        protected_dirs=providers.Callable(
            lambda s: s.protected_dirs(),
            config.settings,
        ),
        builtin_tools=providers.Callable(lambda agent: lambda: agent().builtin_tools, config.agent),
        tool_prefixes=connectors.catalog.provided.tool_prefixes,
        guard_rules=providers.List(
            providers.Singleton(ConsolidationRunRule, conversations=storage.conversations)
        ),
        grant_rules=providers.List(agents.grant_rule, connectors.approval_rule),
        extra_rules=tools.approval_rules,
        allow_rules=approvals.allow_rules,
        allow_rule_uses=approvals.allow_rule_uses,
    )
    tokens = providers.Container(
        TokensContainer,
        tokens=storage.api_tokens,
        clock=common.clock,
        trusted_proxies=app_config.provided.web.trusted_proxies,
    )
    runners = providers.Container(
        RunnersContainer,
        runners=storage.runners,
        api_tokens=tokens.api_tokens,
        agents=agents.catalog,
        audience=users.audience,
        clock=common.clock,
        skills_dir=providers.Callable(lambda s: s.config_dir() / "skills", config.settings),
        wait_seconds=providers.Callable(lambda c: lambda: c().runner_wait_seconds, config.agent),
        claude_dir=config.settings.provided.claude_config_dir,
        repo_dir=config.settings.provided.repo_dir,
    )
    engine = providers.Container(
        EngineContainer,
        languages=users.user_language,
        agent_config=config.agent,
        repo_dir=config.settings.provided.repo_dir,
        timezone=config.timezone,
        memories=storage.memories,
        teams=storage.teams,
        agents=agents.catalog,
        connectors=connectors.catalog,
        board=connectors.board,
        tool_server=tools.server,
        # An anonymous visitor's chat asks nobody: what would be asked is refused.
        policy=providers.Singleton(
            VisitorApprovalPolicy,
            inner=approval_policy.policy,
            conversations=storage.conversations,
        ),
        approvals=approvals.service,
        clock=common.clock,
        variable_resolver=variables.resolver,
        audience=users.audience,
        placement=runners.placement,
        recorder=conversations.recorder,
        files=conversations.files,
        relay=connectors.relay,
        permissions=approvals.permissions,
        registry=storage.registry,
        knowledge=knowledge.access,
        storages=storages.access,
        steering=steering.inbox,
        sign_in_links=providers.Singleton(
            SignInLinks, public_url=app_config.provided.web.public_url
        ),
    )
    usage = providers.Container(
        UsageContainer,
        append_log=storage.append_log,
        clock=common.clock,
        engine=engine.engine,
        users=storage.users,
        conversations=storage.conversations,
        triggers=storage.triggers,
        memories=storage.memories,
        timezone=config.timezone,
        sink=budgets.sink,
        charges=budgets.service_charges,
        estimated=budgets.estimated,
    )
    # Chats, triggers and workflow steps wait for a slot here; the CLI takes memory.
    admission = providers.Container(
        AdmissionContainer,
        agent_config=config.agent,
        engine=usage.metered_engine,
        agents=agents.catalog,
        clock=common.clock,
        runners=storage.runners,
        runner_registry=runners.registry,
        runner_selector=runners.selector,
    )
    # Budgets are asked before a turn takes a slot, so a refused one waits for none.
    budgeted_engine = providers.Singleton(
        BudgetingAgentEngine,
        inner=admission.engine_with_admission,
        gate=budgets.gate,
        messages=budgets.messages,
        languages=users.user_language,
    )
    # Hands work to agents on runners as turns of their own, metered and budgeted
    # like any turn.
    runner_delegation = providers.Singleton(
        RunnerDelegation,
        agents=agents.catalog,
        engine=providers.Singleton(
            BudgetingAgentEngine,
            inner=usage.metered_engine,
            gate=budgets.gate,
            messages=budgets.messages,
            languages=users.user_language,
        ),
        conversations=storage.conversations,
        sessions=storage.remote_sessions,
        audience=users.audience,
    )
    gateway = providers.Container(
        GatewayContainer,
        users=storage.users,
        authorizer=users.authorizer,
        resolver=conversations.resolver,
        recorder=conversations.recorder,
        locks=conversations.locks,
        canceller=conversations.canceller,
        engine=budgeted_engine,
        channels=channels.directory,
        approvals=approvals.service,
        observers=providers.List(channels.web_hub),
        images=conversations.images,
        languages=users.user_language,
        documents=conversations.documents,
        steering=steering.inbox,
    )
    workflows = providers.Container(
        WorkflowsContainer,
        workflows=storage.workflows,
        runs=storage.workflow_runs,
        users=storage.users,
        webhooks=storage.webhooks,
        agents=agents.catalog,
        audience=users.audience,
        authorizer=users.authorizer,
        channels=channels.directory,
        resolver=conversations.resolver,
        recorder=conversations.recorder,
        delivery=gateway.delivery,
        approvals=approvals.service,
        asker=gateway.gateway,
        send_message=tools.send_message,
        send_webhook=tools.send_webhook,
        deny_list_rule=approval_policy.deny_list_rule,
        kept_rules=tools.approval_rules,
        tool_approval_rule=approval_policy.tool_approval_rule,
        ids=common.ids,
        clock=common.clock,
        config=config.workflows,
        icons=config.icons,
        artifacts=conversations.artifacts,
        conversations=storage.conversations,
        gate=budgets.workflow_gate,
    )
    mail = providers.Container(
        MailContainer,
        channels=channels,
        routes=storage.mail_routes,
        agents=storage.agents,
        workflows=storage.workflows,
        users=storage.users,
        audience=users.audience,
        workflow_starter=workflows.runner,
        resolver=conversations.resolver,
        recorder=conversations.recorder,
        documents=conversations.documents,
        delivery=gateway.delivery,
        inbound=gateway.gateway,
        answers=approvals.service,
        config=config.mail,
    )
    triggers = providers.Container(
        TriggersContainer,
        icons=config.icons,
        conversations=storage.conversations,
        resolver=conversations.resolver,
        deleter=conversations.deleter,
        delivery=gateway.delivery,
        verdicts=quiet_verdicts,
        owners=owner_notice,
        gate=budgets.trigger_gate,
        triggers=storage.triggers,
        runs=storage.trigger_runs,
        ids=common.ids,
        users=storage.users,
        channels=channels.directory,
        turns=gateway.gateway,
        workflows=workflows.runner,
        storage_sync=storage_sync.sync,
        clock=common.clock,
        triggers_config=config.triggers,
        sources=providers.List(goals.follow_ups),
    )

    # What the configuration repository holds, one file per document.
    # Every collection kept in the configuration repository: reloaded after an outside
    # commit, a branch switch or a restore (a test keeps the list whole).
    config_collections = providers.List(
        storage.agents,
        storage.skills,
        storage.connectors,
        storage.triggers,
        storage.roles,
        storage.groups,
        storage.teams,
        storage.webhooks,
        storage.embeds,
        storage.workflows,
        storage.runners,
        storage.knowledge,
        storage.storages,
        storage.mail_routes,
        storage.allow_rules,
    )
    config_repo = providers.Container(
        ConfigRepoContainer,
        repo_dir=config.settings.provided.repo_dir,
        store=storage.config_store,
        legacy_store=storage.document_store,
        collections=config_collections,
        mcp_servers=app_config.provided.mcp_servers,
        remotes=storage.git_remotes,
        box=variables.box,
        clock=common.clock,
        known_hosts=config.settings.provided.known_hosts_file.call(),
        settings=config.settings,
    )
    store = providers.Container(
        StoreContainer,
        root=providers.Callable(lambda s: s.data_dir / "store", config.settings),
        builtin_root=providers.Callable(lambda r: r / "builtin", config.settings.provided.repo_dir),
        sources=providers.Callable(lambda live: lambda: live.current().store.sources, config.live),
        config_store=storage.config_store,
        agents=agents.catalog,
        skills=agents.skill_catalog,
        connectors=storage.connectors,
        triggers=storage.triggers,
        workflows=storage.workflows,
        variables=variables.catalog,
        ids=common.ids,
        clock=common.clock,
        secrets=variables.extractor,
        collections=storage.collection_overrides,
        resolver=variables.resolver,
        users=storage.users,
        channels=channels.directory,
        updates_file=config.settings.provided.store_updates_file.call(),
        updates_config=providers.Callable(
            lambda live: lambda: live.current().store_updates, config.live
        ),
        timezone=config.timezone,
        icons=config.icons,
    )
    updates = providers.Container(
        UpdatesContainer,
        users=storage.users,
        channels=channels.directory,
        clock=common.clock,
        state_file=config.settings.provided.aios_updates_file.call(),
        config=providers.Callable(lambda live: lambda: live.current().aios_updates, config.live),
        timezone=config.timezone,
        icons=config.icons,
        current=providers.Callable(lambda: BuildVersion().version),
    )
    cleanup = providers.Container(
        CleanupContainer,
        conversations=storage.conversations,
        deleter=conversations.deleter,
        recorder=conversations.recorder,
        artifacts=conversations.artifacts,
        images=conversations.images,
        approvals=storage.approvals,
        workflow_runs=storage.workflow_runs,
        trigger_runs=storage.trigger_runs,
        goals=storage.goals,
        usage_log=usage.log,
        append_log=storage.append_log,
        audit_trail=storage.audit_trail,
        clock=common.clock,
        claude_dir=config.settings.provided.claude_config_dir,
        state_file=config.settings.provided.cleanup_file.call(),
        config=providers.Callable(lambda live: lambda: live.current().cleanup, config.live),
        timezone=config.timezone,
        knowledge=storage.knowledge,
        knowledge_paths=knowledge.paths,
        knowledge_remover=knowledge.remover,
        storages=storage.storages,
        storage_paths=storage_paths,
        storage_remover=storages.remover,
    )
    consolidation = providers.Container(
        ConsolidationContainer,
        users=storage.users,
        memories=storage.memories,
        versions=storage.memory_versions,
        passes=storage.memory_consolidations,
        conversations=storage.conversations,
        recorder=conversations.recorder,
        resolver=conversations.resolver,
        deleter=conversations.deleter,
        turns=gateway.gateway,
        channels=channels.directory,
        authorizer=users.authorizer,
        audit_trail=storage.audit_trail,
        clock=common.clock,
        ids=common.ids,
        public_url=app_config.provided.web.public_url,
        state_file=config.settings.provided.memory_consolidation_file.call(),
        config=providers.Callable(
            lambda live: lambda: live.current().memory_consolidation, config.live
        ),
        timezone=config.timezone,
    )
    web = providers.Container(
        WebContainer,
        app_config=app_config,
        live_config=config.live,
        agent_config=config.agent,
        approval_config=config.approval,
        permissions_config=config.permissions,
        permission_settings=approvals.permissions,
        config_file=config.settings.provided.resolved_config_file.call(),
        users=storage.users,
        groups=storage.groups,
        teams=storage.teams,
        audience=users.audience,
        conversations=storage.conversations,
        approvals=storage.approvals,
        memories=storage.memories,
        triggers=storage.triggers,
        authorizer=users.authorizer,
        channels=channels.directory,
        web_channel=channels.web,
        web_hub=channels.web_hub,
        embed_channel=channels.embed,
        embeds=storage.embeds,
        deleter=conversations.deleter,
        artifacts=conversations.artifacts,
        images=conversations.images,
        senders=channels.senders,
        webhooks=storage.webhooks,
        webhook_poster=channels.webhook_poster,
        channel_catalog=channels.catalog,
        mail_queue=channels.mail_queue,
        mail_settings=channels.mail_settings,
        mail_hold=channels.mail_hold,
        mail_releases=channels.mail_releases,
        channel_values=channels.values,
        file_root_guard=approval_policy.file_root_guard,
        collection_overrides=storage.collection_overrides,
        resolver=conversations.resolver,
        recorder=conversations.recorder,
        approval_service=approvals.service,
        allow_rules=approvals.allow_rules,
        allow_rule_writer=approvals.allow_rule_writer,
        right_activations=storage.right_activations,
        current_activations=users.right_activations,
        collection_registry=storage.registry,
        trigger_timing=triggers.timing,
        trigger_runner=triggers.runner,
        trigger_run_log=triggers.run_log,
        triggers_config=config.triggers,
        workflows=storage.workflows,
        workflow_runs=storage.workflow_runs,
        goals=storage.goals,
        goal_book=goals.book,
        goal_access=goals.access,
        goal_owners=goals.owners,
        trigger_runs=storage.trigger_runs,
        workflow_runner=workflows.runner,
        workflow_checker=workflows.checker,
        workflow_samples=storage.workflow_samples,
        agent_store=storage.agents,
        skill_store=storage.skills,
        store_installs=store.installs,
        workflow_tester=workflows.tester,
        log_reader=log_reader,
        clock=common.clock,
        ids=common.ids,
        agents=agents.catalog,
        skills=agents.skill_catalog,
        connectors=storage.connectors,
        connector_catalog=connectors.catalog,
        connector_board=connectors.board,
        connector_authorizer=connectors.authorizer,
        connector_tokens=connectors.token_store,
        conversation_continuer=gateway.gateway,
        turn_asker=gateway.gateway,
        deny_list_rule=approval_policy.deny_list_rule,
        code_connector_rule=connectors.approval_rule,
        tool_approval_rule=approval_policy.tool_approval_rule,
        variable_catalog=variables.catalog,
        variable_resolver=variables.resolver,
        connector_probe=engine.connector_probe,
        secret_extractor=variables.extractor,
        config_store=storage.config_store,
        config_collections=config_collections,
        config_branches=config_repo.branches,
        config_remote=config_repo.remote,
        audit_trail=storage.audit_trail,
        usage_statistics=usage.statistics,
        usage_log=usage.log,
        budget_policy=budgets.policy,
        budget_ledger=budgets.ledger,
        budget_extensions=budgets.extensions,
        budgets_config=config.budgets,
        budget_estimated=budgets.estimated,
        claude_credentials=engine.credentials,
        claude_sign_in_check=engine.sign_in_check,
        code_connectors=connectors.code,
        repository_files=config_repo.files,
        conversation_files=conversations.files,
        transcriber=transcription.transcriber,
        transcription_settings=transcription.settings,
        local_models=transcription.local_models,
        local_transcriber=transcription.local,
        synthesizer=synthesis.synthesizer,
        speech_settings=synthesis.settings,
        image_generator=imaging.generator,
        image_settings=imaging.settings,
        local_image_models=imaging.local_models,
        local_image_generator=imaging.local,
        web_passwords=storage.web_passwords,
        web_totps=storage.web_totps,
        web_passkeys=storage.web_passkeys,
        web_sessions=storage.web_sessions,
        api_tokens=tokens.api_tokens,
        appearances=storage.appearances,
        secrets_rotation=variables.rotation,
        secrets_key_source=variables.key_source,
        backup_maker=backup.maker,
        backup_roots=backup.roots,
        backup_cipher=backup.cipher,
        backup_extractor=backup.extractor,
        pending_restore=backup.pending,
        data_dir=config.settings.provided.data_dir,
        owner_password=config.settings.provided.owner_password,
        secret_box=variables.box,
        store_sources=store.catalog,
        store_installer=store.installer,
        store_updater=store.updater,
        store_update_watch=store.watch,
        aios_update_watch=updates.watch,
        cleanup_job=cleanup.job,
        consolidation_job=consolidation.job,
        consolidation_applier=consolidation.applier,
        consolidation_approvers=consolidation.approvers,
        consolidation_preview=consolidation.preview,
        memory_consolidations=storage.memory_consolidations,
        runners=storage.runners,
        runner_registry=runners.registry,
        runner_join=runners.join,
        admission=admission.admission,
        load_board=admission.load_board,
        runner_dist=providers.Callable(lambda s: s.repo_dir / "runner-dist", config.settings),
        knowledge=knowledge,
        knowledge_collections=storage.knowledge,
        storages=storages,
        storage_collection=storage.storages,
        artifact_store=conversations.artifacts,
        storage_sync=storage_sync,
    )
    # The approval service is built long before the web console that knows who may
    # change an agent, and some of what that needs is built with the service: the
    # delegate hands over a getter, resolved the first time somebody answers.
    approvals.checks.override(
        providers.Delegate(
            providers.Callable(
                lambda approvers, goal: [*approvers, goal],
                web.change_approvers,
                goals.approver_check,
            )
        )
    )
    tools.config_change_check.override(providers.Delegate(web.config_change_checks))

    # aios.yaml applied while ai-os runs. In the configuration repository only a
    # commit counts, as for the rest of the configuration.
    app_config_watcher = providers.Singleton(
        AppConfigWatcher, config=config.live, read=web.aios_yaml.provided.read_committed
    )
    # Edits on disk that no commit holds: a lost index put back, the owners told.
    uncommitted_watch = providers.Singleton(
        UncommittedEditsWatch,
        store=storage.config_store,
        owners=owner_notice,
        marker=config.settings.provided.uncommitted_notice_file.call(),
    )
    # The triggers loop always runs: it reads `triggers.enabled` on every tick.
    background = providers.Callable(
        lambda config, server, *services: [
            *services,
            *([server] if config.web.enabled else []),
        ],
        app_config,
        web.server,
        app_config_watcher,
        config_repo.watcher,
        uncommitted_watch,
        connectors.renewer,
        triggers.loop,
        workflows.runner,
        store.watch,
        updates.watch,
        cleanup.job,
        consolidation.job,
        knowledge.job,
    )
    notice = providers.Singleton(
        StartupNotice,
        users=storage.users,
        channels=channels.directory,
        clock=common.clock,
        marker=config.settings.provided.startup_notice_file.call(),
        icons=config.icons,
    )
    application = providers.Singleton(
        Application,
        registry=storage.registry,
        startup=providers.List(
            backup.restore_audit,
            # Every secret onto the key in use before anything reads one; after a
            # restore, also those of a backup made with a previous key.
            variables.rotation,
            variables.legacy_files_removal,
            # The repository first: roles live in it, and the owner needs them.
            config_repo.initializer,
            providers.Singleton(
                TriggersMigration,
                store=storage.config_store,
                state=storage.document_store,
                collections=config_collections,
                config=web.aios_yaml,
            ),
            providers.Singleton(
                TriggerNamesMigration, store=storage.config_store, triggers=storage.triggers
            ),
            providers.Singleton(
                AccessListsMigration,
                store=storage.config_store,
                agents=storage.agents,
                connectors=storage.connectors,
            ),
            providers.Singleton(
                GroupsMigration,
                store=storage.config_store,
                users=storage.users,
                roles=storage.roles,
                groups=storage.groups,
                config=web.aios_yaml,
            ),
            providers.Singleton(
                PermissionNamesMigration, store=storage.config_store, groups=storage.groups
            ),
            providers.Singleton(
                ApprovalRightsMigration, store=storage.config_store, groups=storage.groups
            ),
            # After GroupsMigration, which still reads `collection_access`.
            providers.Singleton(
                PermissionsMigration,
                store=storage.config_store,
                agents=storage.agents,
                config=web.aios_yaml,
                collections=storage.collection_overrides,
                new_installation=providers.Callable(
                    lambda made: lambda: made.created, config_repo.initializer
                ),
            ),
            # ai-os's own agents: installed on a new installation, kept up to date on
            # every start. After the migrations, which they are written for already.
            store.builtin_sync,
            users.bootstrapper,
            web.owner_password_seed,
            config_repo.remote_from_env,
            config_repo.skills_link,
            connectors.migration,
            providers.Singleton(
                ConnectorSettingsMigration, config=web.aios_yaml, connectors=storage.connectors
            ),
            providers.Singleton(
                RemoteAgentsBinding, slot=tools.remote_agents, delegation=runner_delegation
            ),
            providers.Singleton(
                WorkflowsBinding, slot=tools.workflow_starter, runner=workflows.runner
            ),
            mail.binding,
            providers.Singleton(
                ConnectorInputBinding,
                slot=tools.connector_inputs,
                fetcher=providers.Singleton(
                    ConnectorInputFetcher,
                    catalog=connectors.catalog,
                    opener=providers.Singleton(ConnectorClientOpener),
                    policy=approval_policy.policy,
                    approvals=approvals.service,
                ),
            ),
            providers.Singleton(
                AgentStarterBinding,
                slot=tools.agent_starter,
                starter=providers.Singleton(
                    BackgroundAgentStarter,
                    threads=providers.Singleton(ThreadOpener, channels=channels.directory),
                    turns=gateway.gateway,
                    conversations=storage.conversations,
                    icons=config.icons,
                ),
            ),
        ),
        approvals=approvals.service,
        channels=channels.directory,
        gateway=gateway.gateway,
        background=background,
        notice=notice,
    )
