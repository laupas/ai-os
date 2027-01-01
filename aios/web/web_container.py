from pathlib import Path

from dependency_injector import containers, providers

from aios.agents.data_reach import DataReach
from aios.approvals.approver_rights import ApproverRights
from aios.approvals.config_change_checks import ConfigChangeChecks
from aios.approvals.connector_change_approver import ConnectorChangeApprover
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.approvals.trigger_write_approver import TriggerWriteApprover
from aios.audit.audit_feed import AuditFeed
from aios.audit.config_history import ConfigHistory
from aios.common.build_version import BuildVersion
from aios.connectors.connector_client_opener import ConnectorClientOpener
from aios.conversations.document_preview import DocumentPreview
from aios.conversations.thread_opener import ThreadOpener
from aios.disk.folder_explorer import FolderExplorer
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.renames.renames_container import RenamesContainer
from aios.shell.shell_launcher import ShellLauncher
from aios.storages.readable_artifacts import ReadableArtifacts
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.ai_image_mark import AiImageMark
from aios.tools.message_routes import MessageRoutes
from aios.tools.storage_write_content import StorageWriteContent
from aios.triggers.trigger_webhook_tokens import TriggerWebhookTokens
from aios.users.activation_notifier import ActivationNotifier
from aios.users.group_limits import GroupLimits
from aios.users.team_guard import TeamGuard
from aios.web.agent_change_approver import AgentChangeApprover
from aios.web.agent_edit_scope import AgentEditScope
from aios.web.aios_yaml_file import AiosYamlFile
from aios.web.api_docs.openapi_builder import OpenApiBuilder
from aios.web.approval_file_reader import ApprovalFileReader
from aios.web.approval_json import ApprovalJson
from aios.web.audio_transcription import AudioTranscription
from aios.web.audit_middleware import AuditMiddleware
from aios.web.client_address import ClientAddress
from aios.web.conversation_chat import ConversationChat
from aios.web.embed.embed_access import EmbedAccess
from aios.web.embed.embed_auth import EmbedAuth
from aios.web.embed.embed_context_reader import EmbedContextReader
from aios.web.embed.embed_handoffs import EmbedHandoffs
from aios.web.embed.guest_accounts import GuestAccounts
from aios.web.login.chat_code_login import ChatCodeLogin
from aios.web.login.code_messenger import CodeMessenger
from aios.web.login.console_users import ConsoleUsers
from aios.web.login.login_throttle import LoginThrottle
from aios.web.login.new_user_maker import NewUserMaker
from aios.web.login.new_user_policy import NewUserPolicy
from aios.web.login.owner_password_seed import OwnerPasswordSeed
from aios.web.login.passkey_login import PasskeyLogin
from aios.web.login.password_hasher import PasswordHasher
from aios.web.login.password_login import PasswordLogin
from aios.web.login.pick_login import PickLogin
from aios.web.login.second_step import SecondStep
from aios.web.login.second_step_tickets import SecondStepTickets
from aios.web.login.sign_in_codes import SignInCodes
from aios.web.login.sso.group_sync import GroupSync
from aios.web.login.sso.group_values_seen import GroupValuesSeen
from aios.web.login.sso.oidc_client import OidcClient
from aios.web.login.sso.sso_attempts import SsoAttempts
from aios.web.login.sso.sso_login import SsoLogin
from aios.web.login.sso.team_sync import TeamSync
from aios.web.login.web_passkeys import WebPasskeys
from aios.web.login.web_passwords import WebPasswords
from aios.web.login.web_sessions import WebSessions
from aios.web.login.web_totps import WebTotps
from aios.web.mcp.mcp_call_conversation import McpCallConversation
from aios.web.mcp.mcp_connector_rule import McpConnectorRule
from aios.web.mcp.mcp_connector_tools import McpConnectorTools
from aios.web.mcp.mcp_offer import McpOffer
from aios.web.mcp.mcp_tools import McpTools
from aios.web.public_address import PublicAddress
from aios.web.rate.rate_limiter import RateLimiter
from aios.web.restart_request import RestartRequest
from aios.web.routes.activation_routes import ActivationRoutes
from aios.web.routes.agent_routes import AgentRoutes
from aios.web.routes.aios_update_routes import AiosUpdateRoutes
from aios.web.routes.allow_rule_routes import AllowRuleRoutes
from aios.web.routes.api_docs_routes import ApiDocsRoutes
from aios.web.routes.appearance_routes import AppearanceRoutes
from aios.web.routes.approval_routes import ApprovalRoutes
from aios.web.routes.artifact_routes import ArtifactRoutes
from aios.web.routes.audit_routes import AuditRoutes
from aios.web.routes.backup_routes import BackupRoutes
from aios.web.routes.budget_routes import BudgetRoutes
from aios.web.routes.channel_settings_routes import ChannelSettingsRoutes
from aios.web.routes.claude_settings_routes import ClaudeSettingsRoutes
from aios.web.routes.cleanup_routes import CleanupRoutes
from aios.web.routes.connector_auth_routes import ConnectorAuthRoutes
from aios.web.routes.connector_routes import ConnectorRoutes
from aios.web.routes.conversation_goal_routes import ConversationGoalRoutes
from aios.web.routes.conversation_routes import ConversationRoutes
from aios.web.routes.disk_routes import DiskRoutes
from aios.web.routes.embed_chat_routes import EmbedChatRoutes
from aios.web.routes.embed_page_routes import EmbedPageRoutes
from aios.web.routes.embed_settings_routes import EmbedSettingsRoutes
from aios.web.routes.embed_sign_in_routes import EmbedSignInRoutes
from aios.web.routes.emoji_preview_routes import EmojiPreviewRoutes
from aios.web.routes.files_settings_routes import FilesSettingsRoutes
from aios.web.routes.git_routes import GitRoutes
from aios.web.routes.goal_routes import GoalRoutes
from aios.web.routes.health_routes import HealthRoutes
from aios.web.routes.held_mail_routes import HeldMailRoutes
from aios.web.routes.history_routes import HistoryRoutes
from aios.web.routes.image_settings_routes import ImageSettingsRoutes
from aios.web.routes.knowledge_routes import KnowledgeRoutes
from aios.web.routes.knowledge_settings_routes import KnowledgeSettingsRoutes
from aios.web.routes.language_routes import LanguageRoutes
from aios.web.routes.load_routes import LoadRoutes
from aios.web.routes.log_routes import LogRoutes
from aios.web.routes.login_routes import LoginRoutes
from aios.web.routes.mcp_routes import McpRoutes
from aios.web.routes.memory_auto_apply_routes import MemoryAutoApplyRoutes
from aios.web.routes.memory_consolidation_routes import MemoryConsolidationRoutes
from aios.web.routes.memory_routes import MemoryRoutes
from aios.web.routes.passkey_routes import PasskeyRoutes
from aios.web.routes.password_routes import PasswordRoutes
from aios.web.routes.reach_routes import ReachRoutes
from aios.web.routes.rename_routes import RenameRoutes
from aios.web.routes.repository_routes import RepositoryRoutes
from aios.web.routes.resend_mail_hook_routes import ResendMailHookRoutes
from aios.web.routes.runner_hook_routes import RunnerHookRoutes
from aios.web.routes.runner_routes import RunnerRoutes
from aios.web.routes.security_routes import SecurityRoutes
from aios.web.routes.session_routes import SessionRoutes
from aios.web.routes.settings_routes import SettingsRoutes
from aios.web.routes.settings_section_routes import SettingsSectionRoutes
from aios.web.routes.shell_routes import ShellRoutes
from aios.web.routes.skill_routes import SkillRoutes
from aios.web.routes.speech_settings_routes import SpeechSettingsRoutes
from aios.web.routes.storage_routes import StorageRoutes
from aios.web.routes.store_routes import StoreRoutes
from aios.web.routes.team_routes import TeamRoutes
from aios.web.routes.token_routes import TokenRoutes
from aios.web.routes.totp_routes import TotpRoutes
from aios.web.routes.trigger_hook_routes import TriggerHookRoutes
from aios.web.routes.trigger_routes import TriggerRoutes
from aios.web.routes.usage_routes import UsageRoutes
from aios.web.routes.variable_routes import VariableRoutes
from aios.web.routes.voice_routes import VoiceRoutes
from aios.web.routes.voice_settings_routes import VoiceSettingsRoutes
from aios.web.routes.web_auth_settings_routes import WebAuthSettingsRoutes
from aios.web.routes.webhook_routes import WebhookRoutes
from aios.web.routes.workflow_routes import WorkflowRoutes
from aios.web.security_headers import SecurityHeaders
from aios.web.settings_variables import SettingsVariables
from aios.web.skill_change_approver import SkillChangeApprover
from aios.web.speech_synthesis import SpeechSynthesis
from aios.web.web_auth import WebAuth
from aios.web.web_identity_factory import WebIdentityFactory
from aios.web.web_server import STATIC_DIR, WebServer


class WebContainer(containers.DeclarativeContainer):
    """The web console. A new API area is a `WebRoutes` class plus an entry in
    `routes`."""

    app_config = providers.Dependency()  # aios.yaml as ai-os started
    live_config = providers.Dependency()
    agent_config = providers.Dependency()  # a getter: `agent` as it is now
    approval_config = providers.Dependency()  # a getter: `approval` as it is now
    permissions_config = providers.Dependency(default=dict)  # a getter: `permissions` now
    permission_settings = providers.Dependency(default=None)
    config_file = providers.Dependency()
    users = providers.Dependency()
    groups = providers.Dependency()
    teams = providers.Dependency()
    audience = providers.Dependency()
    conversations = providers.Dependency()
    approvals = providers.Dependency()
    memories = providers.Dependency()
    triggers = providers.Dependency()
    authorizer = providers.Dependency()
    channels = providers.Dependency()
    web_channel = providers.Dependency()
    web_hub = providers.Dependency()
    embed_channel = providers.Dependency()
    embeds = providers.Dependency()
    deleter = providers.Dependency()
    artifacts = providers.Dependency()
    images = providers.Dependency(default=None)
    senders = providers.Dependency()
    webhooks = providers.Dependency()
    webhook_poster = providers.Dependency()
    resolver = providers.Dependency()
    recorder = providers.Dependency()
    approval_service = providers.Dependency()
    allow_rules = providers.Dependency()  # `AllowRules`
    allow_rule_writer = providers.Dependency()
    right_activations = providers.Dependency()  # the `right-activations` collection
    current_activations = providers.Dependency()  # `RightActivations`
    collection_registry = providers.Dependency()
    trigger_timing = providers.Dependency()
    trigger_runner = providers.Dependency()
    trigger_run_log = providers.Dependency()
    triggers_config = providers.Dependency()  # a getter: `triggers` as it is now
    workflows = providers.Dependency()
    workflow_runs = providers.Dependency()
    trigger_runs = providers.Dependency()
    goals = providers.Dependency()  # the collection
    goal_book = providers.Dependency()
    goal_access = providers.Dependency()
    goal_owners = providers.Dependency()
    workflow_runner = providers.Dependency()
    workflow_checker = providers.Dependency()
    workflow_samples = providers.Dependency()
    agent_store = providers.Dependency()
    skill_store = providers.Dependency()
    store_installs = providers.Dependency()
    workflow_tester = providers.Dependency()
    log_reader = providers.Dependency()
    clock = providers.Dependency()
    ids = providers.Dependency()
    agents = providers.Dependency()
    skills = providers.Dependency()
    connectors = providers.Dependency()
    connector_catalog = providers.Dependency()
    connector_board = providers.Dependency()
    connector_authorizer = providers.Dependency()
    connector_tokens = providers.Dependency()
    conversation_continuer = providers.Dependency(default=None)
    variable_catalog = providers.Dependency()
    variable_resolver = providers.Dependency()
    connector_probe = providers.Dependency(default=None)
    secret_extractor = providers.Dependency(default=None)
    config_store = providers.Dependency()
    config_collections = providers.Dependency()
    config_branches = providers.Dependency()
    config_remote = providers.Dependency()
    audit_trail = providers.Dependency()
    usage_statistics = providers.Dependency()
    usage_log = providers.Dependency()
    budget_policy = providers.Dependency()
    budget_ledger = providers.Dependency()
    budget_extensions = providers.Dependency()
    budgets_config = providers.Dependency()  # a getter: `budgets` in aios.yaml
    budget_estimated = providers.Dependency()  # a getter: costs are estimates
    claude_credentials = providers.Dependency(default=None)
    claude_sign_in_check = providers.Dependency(default=None)
    channel_catalog = providers.Dependency()
    channel_values = providers.Dependency()
    mail_queue = providers.Dependency(default=None)
    mail_settings = providers.Dependency(default=None)
    mail_hold = providers.Dependency(default=None)
    mail_releases = providers.Dependency(default=None)
    file_root_guard = providers.Dependency()
    collection_overrides = providers.Dependency(default=None)
    code_connectors = providers.Dependency(default=None)
    repository_files = providers.Dependency()
    conversation_files = providers.Dependency()
    transcriber = providers.Dependency()
    transcription_settings = providers.Dependency()
    local_models = providers.Dependency()
    local_transcriber = providers.Dependency()
    synthesizer = providers.Dependency()
    speech_settings = providers.Dependency()
    image_generator = providers.Dependency()
    image_settings = providers.Dependency()
    local_image_models = providers.Dependency()
    local_image_generator = providers.Dependency()
    web_passwords = providers.Dependency()
    web_totps = providers.Dependency()
    web_passkeys = providers.Dependency()
    web_sessions = providers.Dependency()
    api_tokens = providers.Dependency()
    turn_asker = providers.Dependency()
    # The rules a direct connector call from an MCP client is held to after its grants.
    deny_list_rule = providers.Dependency(default=None)
    code_connector_rule = providers.Dependency(default=None)
    tool_approval_rule = providers.Dependency(default=None)
    appearances = providers.Dependency()
    secrets_rotation = providers.Dependency()
    secrets_key_source = providers.Dependency()
    backup_maker = providers.Dependency()
    backup_roots = providers.Dependency()
    backup_cipher = providers.Dependency()
    backup_extractor = providers.Dependency()
    pending_restore = providers.Dependency()
    data_dir = providers.Dependency()
    owner_password = providers.Dependency(default=None)
    secret_box = providers.Dependency()
    store_sources = providers.Dependency()
    store_installer = providers.Dependency()
    store_updater = providers.Dependency()
    store_update_watch = providers.Dependency()
    aios_update_watch = providers.Dependency()
    cleanup_job = providers.Dependency()
    consolidation_job = providers.Dependency()
    consolidation_applier = providers.Dependency()
    consolidation_approvers = providers.Dependency()
    consolidation_preview = providers.Dependency()
    memory_consolidations = providers.Dependency()
    runners = providers.Dependency()
    runner_registry = providers.Dependency()
    admission = providers.Dependency(default=None)
    load_board = providers.Dependency(default=None)
    runner_join = providers.Dependency()
    runner_dist = providers.Dependency()
    knowledge = providers.DependenciesContainer()  # KnowledgeContainer
    knowledge_collections = providers.Dependency()
    storages = providers.DependenciesContainer()  # StoragesContainer
    storage_collection = providers.Dependency()
    artifact_store = providers.Dependency()
    storage_sync = providers.DependenciesContainer()  # StorageSyncContainer

    # The console's own logins (`web.auth.logins`: password, code, sso side by side, or
    # `pick` alone). A new way of signing in is a `WebLogin` plus an entry in `logins`.
    console_users = providers.Singleton(ConsoleUsers, users=users, authorizer=authorizer)
    passwords = providers.Singleton(
        WebPasswords,
        passwords=web_passwords,
        hasher=providers.Singleton(PasswordHasher),
        clock=clock,
    )
    totps = providers.Singleton(WebTotps, totps=web_totps, box=secret_box, clock=clock)
    passkeys = providers.Singleton(WebPasskeys, passkeys=web_passkeys, clock=clock)
    owner_password_seed = providers.Singleton(
        OwnerPasswordSeed,
        users=users,
        passwords=passwords,
        password=owner_password,
        generate=providers.Callable(
            lambda web: (
                web.enabled and web.auth is not None and "password" in web.auth.own_logins()
            ),
            app_config.provided.web,
        ),
    )
    code_messenger = providers.Singleton(CodeMessenger, channels=channels, senders=senders)
    # Wrong passwords and wrong second-step codes count together, wherever given.
    password_throttle = providers.Singleton(LoginThrottle, clock=clock)
    second_step = providers.Singleton(
        SecondStep,
        totps=totps,
        tickets=providers.Singleton(SecondStepTickets, clock=clock),
        codes=providers.Singleton(SignInCodes, clock=clock),
        messenger=code_messenger,
        throttle=password_throttle,
    )
    client_address = providers.Singleton(
        ClientAddress, trusted_proxies=app_config.provided.web.trusted_proxies
    )
    sessions = providers.Singleton(
        WebSessions,
        sessions=web_sessions,
        clock=clock,
        address=client_address,
        public=providers.Singleton(PublicAddress, app_config.provided.web.public_url),
    )
    trigger_webhook_tokens = providers.Singleton(TriggerWebhookTokens, tokens=api_tokens)
    mcp_offer = providers.Singleton(McpOffer, groups=groups)
    new_user_maker = providers.Singleton(NewUserMaker, users=users, groups=groups, ids=ids)
    group_sync = providers.Singleton(GroupSync, users=users, groups=groups)
    group_values_seen = providers.Singleton(GroupValuesSeen)
    logins = providers.List(
        providers.Singleton(PickLogin, users=console_users),
        providers.Singleton(
            PasswordLogin,
            users=console_users,
            passwords=passwords,
            throttle=password_throttle,
            second=second_step,
        ),
        providers.Singleton(
            ChatCodeLogin,
            users=console_users,
            codes=providers.Singleton(SignInCodes, clock=clock),
            messenger=code_messenger,
            throttle=providers.Singleton(LoginThrottle, clock=clock),
        ),
        providers.Singleton(
            SsoLogin,
            users=console_users,
            attempts=providers.Singleton(SsoAttempts, clock=clock),
            client=providers.Singleton(OidcClient),
            secrets=variable_resolver,
            maker=new_user_maker,
            sync=group_sync,
            seen=group_values_seen,
            team_sync=providers.Singleton(TeamSync, users=users, teams=teams),
            second=second_step,
        ),
        providers.Singleton(
            PasskeyLogin,
            users=console_users,
            passkeys=passkeys,
            public_url=app_config.provided.web.public_url,
        ),
    )
    identities = providers.Singleton(
        WebIdentityFactory, sessions=sessions, users=console_users, logins=logins
    )
    login = providers.Singleton(
        lambda factory, web: factory.login_for(web.effective_auth()),
        identities,
        app_config.provided.web,
    )
    identity = providers.Singleton(
        lambda factory, web: factory.create(web), identities, app_config.provided.web
    )
    # Embedded chats sign in through the console's own login; without one there are none.
    embed_access = providers.Singleton(
        EmbedAccess,
        embeds=embeds,
        agents=agents,
        audience=audience,
        authorizer=authorizer,
        users=users,
        knowledge=knowledge.access,
    )
    embed_auth = providers.Singleton(
        lambda login, tokens, users, access, authorizer: (
            EmbedAuth(tokens, login, users, access, authorizer) if login is not None else None
        ),
        login,
        api_tokens,
        console_users,
        embed_access,
        authorizer,
    )
    embed_handoffs = providers.Singleton(
        lambda login, tokens, sessions, clock: (
            EmbedHandoffs(tokens, login, sessions, clock) if login is not None else None
        ),
        login,
        api_tokens,
        sessions,
        clock,
    )
    audio_transcription = providers.Singleton(AudioTranscription, transcriber=transcriber)
    speech_synthesis = providers.Singleton(SpeechSynthesis, synthesizer=synthesizer)
    approval_files = providers.Singleton(ApprovalFileReader, files=conversation_files)
    approval_json = providers.Singleton(
        ApprovalJson, users=users, judge=approval_service.provided.judge, teams=teams
    )
    conversation_chat = providers.Singleton(
        ConversationChat,
        users=users,
        recorder=recorder,
        hub=web_hub,
        approvals=approvals,
        images=images,
    )
    auth = providers.Singleton(
        WebAuth,
        identity=identity,
        users=users,
        authorizer=authorizer,
        login_page=providers.Callable(lambda login: login is not None, login),
        new_users=providers.Callable(
            lambda web, maker: NewUserPolicy.of(web.effective_auth(), maker),
            app_config.provided.web,
            new_user_maker,
        ),
        embeds=embed_auth,
        tokens=api_tokens,
    )
    restart = providers.Singleton(RestartRequest)
    aios_yaml = providers.Singleton(
        AiosYamlFile, config_file=config_file, store=config_store, live=live_config
    )
    renames = providers.Container(
        RenamesContainer,
        store=config_store,
        agents=agent_store,
        skills=skill_store,
        connectors=connectors,
        webhooks=webhooks,
        workflows=workflows,
        workflow_samples=workflow_samples,
        workflow_runs=workflow_runs,
        trigger_runs=trigger_runs,
        goals=goals,
        triggers=triggers,
        embeds=embeds,
        conversations=conversations,
        tokens=connector_tokens,
        installs=store_installs,
        aios_yaml=aios_yaml,
        state_root=providers.Callable(lambda d: Path(d) / "connector-state", data_dir),
        knowledge=knowledge_collections,
        knowledge_data=knowledge.remover,
        storages=storage_collection,
        storage_data=storages.remover,
        storage_triggers=triggers,
    )
    audit = providers.Singleton(AuditMiddleware, trail=audit_trail)
    audit_feed = providers.Singleton(
        AuditFeed,
        trail=audit_trail,
        history=providers.Singleton(ConfigHistory, repo=config_store.provided.repo),
    )

    agent_edit_scope = providers.Singleton(
        AgentEditScope,
        agents=agents,
        connectors=connector_catalog,
        groups=groups,
        audience=audience,
        permissions=permission_settings,
        registry=collection_registry,
        manager_tools=providers.Callable(
            lambda agent: lambda: agent().manager_builtin_tools, agent_config
        ),
    )
    # Who may approve the configurator changing an agent: given to the approval
    # service, which is built before this container (`ApplicationContainer`).
    agent_change_approver = providers.Singleton(
        AgentChangeApprover, agents=agents, scope=agent_edit_scope, authorizer=authorizer
    )
    # Who could make a change themselves may approve an agent making it.
    change_approvers = providers.List(
        agent_change_approver,
        providers.Singleton(
            SkillChangeApprover, agents=agents, scope=agent_edit_scope, authorizer=authorizer
        ),
        providers.Singleton(ConnectorChangeApprover, authorizer=authorizer),
        providers.Singleton(TriggerWriteApprover, authorizer=authorizer, triggers=triggers),
    )
    team_guard = providers.Singleton(TeamGuard, users=users, authorizer=authorizer)
    config_change_checks = providers.Singleton(
        ConfigChangeChecks, authorizer=authorizer, approvers=change_approvers
    )
    routes = providers.List(
        providers.Singleton(
            HealthRoutes,
            config=app_config,
            channels=channels,
            senders=senders,
            conversations=conversations,
            approvals=approvals,
            memories=memories,
            triggers=triggers,
            users=users,
            log_reader=log_reader,
            clock=clock,
            connectors=connector_catalog,
            build=providers.Singleton(BuildVersion),
            approver_rights=providers.Singleton(ApproverRights, registry=collection_registry),
            authorizer=authorizer,
            credentials=claude_credentials,
            live=live_config,
        ),
        providers.Singleton(
            LoginRoutes,
            login=login,
            sessions=sessions,
            days=providers.Callable(
                lambda web: web.effective_auth().session_days, app_config.provided.web
            ),
            public_url=app_config.provided.web.public_url,
            idle_minutes=providers.Callable(
                lambda web: web.effective_auth().idle_minutes, app_config.provided.web
            ),
        ),
        providers.Singleton(
            SessionRoutes,
            sessions=sessions,
            users=users,
            own_login=providers.Callable(lambda login: login is not None, login),
        ),
        providers.Singleton(
            TokenRoutes,
            tokens=api_tokens,
            users=users,
            trail=audit_trail,
            authorizer=authorizer,
        ),
        providers.Singleton(
            McpRoutes,
            tools=providers.Singleton(
                McpTools,
                asker=turn_asker,
                resolver=resolver,
                recorder=recorder,
                channel=web_channel,
                agents=agents,
                audience=audience,
                connectors=providers.Singleton(
                    McpConnectorTools,
                    offer=mcp_offer,
                    catalog=connector_catalog,
                    audience=audience,
                    opener=providers.Singleton(ConnectorClientOpener),
                    # As an agent's call is decided, with the groups' offers for its grants.
                    policy=providers.Singleton(
                        RuleBasedApprovalPolicy,
                        rules=providers.Callable(
                            lambda offer, catalog, audience, deny, code, ask: [
                                McpConnectorRule(offer, catalog, audience),
                                *(r for r in (deny, code, ask) if r is not None),
                            ],
                            mcp_offer,
                            connector_catalog,
                            audience,
                            deny_list_rule,
                            code_connector_rule,
                            tool_approval_rule,
                        ),
                    ),
                    approvals=approval_service,
                    conversation=providers.Singleton(
                        McpCallConversation, resolver=resolver, recorder=recorder
                    ),
                    trail=audit_trail,
                ),
            ),
            version=providers.Singleton(BuildVersion).provided.version,
        ),
        providers.Singleton(
            ApiDocsRoutes,
            live=live_config.provided.current,
            builder=providers.Singleton(OpenApiBuilder),
        ),
        providers.Singleton(
            ShellRoutes,
            live=live_config.provided.current,
            launcher=providers.Singleton(ShellLauncher, cwd=data_dir),
            trail=audit_trail,
            public_url=app_config.provided.web.public_url,
        ),
        providers.Singleton(
            PasswordRoutes,
            passwords=passwords,
            users=users,
            authorizer=authorizer,
            sessions=sessions,
            totps=totps,
            passkeys=passkeys,
        ),
        providers.Singleton(TotpRoutes, totps=totps, throttle=password_throttle),
        providers.Singleton(
            PasskeyRoutes,
            passkeys=passkeys,
            public_url=app_config.provided.web.public_url,
            messenger=code_messenger,
        ),
        providers.Singleton(AppearanceRoutes, appearances=appearances),
        providers.Singleton(LanguageRoutes, users=users),
        providers.Singleton(
            ReachRoutes,
            users=users,
            threads=providers.Singleton(ThreadOpener, channels=channels),
            routes=providers.Singleton(MessageRoutes, senders=senders),
        ),
        providers.Singleton(SecurityRoutes, rotation=secrets_rotation, source=secrets_key_source),
        providers.Singleton(
            BackupRoutes,
            maker=backup_maker,
            cipher=backup_cipher,
            extractor=backup_extractor,
            pending=pending_restore,
            roots=backup_roots,
        ),
        providers.Singleton(
            DiskRoutes,
            explorer=providers.Singleton(FolderExplorer, roots=backup_roots),
        ),
        providers.Singleton(LogRoutes, log_reader=log_reader, clock=clock),
        providers.Singleton(AuditRoutes, feed=audit_feed),
        providers.Singleton(
            UsageRoutes,
            statistics=usage_statistics,
            usage=usage_log,
            trail=audit_trail,
            clock=clock,
        ),
        providers.Singleton(
            BudgetRoutes,
            policy=budget_policy,
            ledger=budget_ledger,
            extensions=budget_extensions,
            users=users,
            groups=groups,
            config=budgets_config,
            estimated=budget_estimated,
        ),
        providers.Singleton(RepositoryRoutes, files=repository_files),
        providers.Singleton(
            ConversationRoutes,
            conversations=conversations,
            users=users,
            resolver=resolver,
            recorder=recorder,
            channel=web_channel,
            chat=conversation_chat,
            deleter=deleter,
            agents=agents,
            audience=audience,
            teams=teams,
        ),
        providers.Singleton(
            GoalRoutes,
            goals=goals,
            book=goal_book,
            access=goal_access,
            owners=goal_owners,
            runs=trigger_run_log,
            users=users,
            conversations=conversations,
            agents=agent_store,
            teams=teams,
        ),
        providers.Singleton(
            ConversationGoalRoutes,
            conversations=conversations,
            goals=goals,
            book=goal_book,
            access=goal_access,
        ),
        providers.Singleton(
            TeamRoutes,
            teams=teams,
            users=users,
            memories=memories,
            conversations=conversations,
            guard=team_guard,
        ),
        providers.Singleton(
            EmbedSignInRoutes,
            access=embed_access,
            handoffs=embed_handoffs,
            tokens=api_tokens,
            trail=audit_trail,
        ),
        providers.Singleton(
            EmbedChatRoutes,
            access=embed_access,
            conversations=conversations,
            resolver=resolver,
            channel=embed_channel,
            chat=conversation_chat,
            approvals=approvals,
            service=approval_service,
            context=providers.Singleton(EmbedContextReader),
            files=approval_files,
            transcription=audio_transcription,
        ),
        providers.Singleton(EmbedPageRoutes, access=embed_access, static_dir=STATIC_DIR),
        providers.Singleton(
            EmbedSettingsRoutes,
            embeds=embeds,
            agents=agents,
            groups=groups,
            own_login=providers.Callable(lambda login: login is not None, login),
            users=users,
            access=embed_access,
            guests=providers.Singleton(GuestAccounts, users=users),
            knowledge=knowledge.access,
            tokens=api_tokens,
        ),
        providers.Singleton(
            ArtifactRoutes,
            artifacts=artifacts,
            conversations=conversations,
            preview=providers.Singleton(DocumentPreview),
        ),
        providers.Singleton(
            ApprovalRoutes,
            approvals=approvals,
            service=approval_service,
            files=approval_files,
            shown=approval_json,
        ),
        providers.Singleton(
            VoiceRoutes,
            transcription=audio_transcription,
            speech=speech_synthesis,
            speech_settings=speech_settings,
        ),
        providers.Singleton(
            StoreRoutes,
            sources=store_sources,
            installer=store_installer,
            config=aios_yaml,
            resolver=variable_resolver,
            updater=store_updater,
            watch=store_update_watch,
        ),
        providers.Singleton(AiosUpdateRoutes, watch=aios_update_watch),
        providers.Singleton(CleanupRoutes, job=cleanup_job),
        providers.Singleton(
            MemoryConsolidationRoutes,
            passes=memory_consolidations,
            users=users,
            applier=consolidation_applier,
            approvers=consolidation_approvers,
            job=consolidation_job,
            preview=consolidation_preview,
        ),
        providers.Singleton(MemoryAutoApplyRoutes, users=users),
        providers.Singleton(
            AllowRuleRoutes, rules=allow_rules, writer=allow_rule_writer, users=users, teams=teams
        ),
        providers.Singleton(
            ActivationRoutes,
            activations=right_activations,
            current=current_activations,
            authorizer=authorizer,
            notifier=providers.Singleton(
                ActivationNotifier,
                users=users,
                authorizer=authorizer,
                threads=providers.Singleton(ThreadOpener, channels=channels),
            ),
            clock=clock,
            ids=ids,
        ),
        providers.Singleton(
            TriggerRoutes,
            triggers=triggers,
            timing=trigger_timing,
            runner=trigger_runner,
            runs=trigger_run_log,
            clock=clock,
            users=users,
            agents=agents,
            audience=audience,
            webhook_tokens=trigger_webhook_tokens,
            workflows=workflows,
            threads=providers.Singleton(ThreadOpener, channels=channels),
            storages=storage_collection,
            authorizer=authorizer,
        ),
        providers.Singleton(RenameRoutes, service=renames.service, triggers=triggers),
        providers.Singleton(
            WorkflowRoutes,
            workflows=workflows,
            runs=workflow_runs,
            runner=workflow_runner,
            checker=workflow_checker,
            users=users,
            agents=agents,
            webhooks=webhooks,
            senders=senders,
            audience=audience,
            groups=groups,
            samples=workflow_samples,
            tester=workflow_tester,
            clock=clock,
        ),
        providers.Singleton(LoadRoutes, board=load_board),
        providers.Singleton(
            ResendMailHookRoutes,
            queue=mail_queue,
            settings=mail_settings.provided.read,
            is_on=providers.Callable(lambda c: lambda: c.is_on("mail"), channel_catalog),
        ),
        providers.Singleton(HeldMailRoutes, hold=mail_hold, releases=mail_releases),
        providers.Singleton(
            TriggerHookRoutes,
            triggers=triggers,
            tokens=trigger_webhook_tokens,
            runner=trigger_runner,
            clock=clock,
            config=triggers_config,
            admission=admission,
        ),
        providers.Singleton(
            MemoryRoutes,
            memories=memories,
            users=users,
            ids=ids,
            clock=clock,
            section=providers.Singleton(MemoryPromptSection, memories=memories, teams=teams),
            teams=teams,
        ),
        providers.Singleton(
            AgentRoutes,
            agents=agents,
            skills=skills,
            connectors=connector_catalog,
            board=connector_board,
            builtin_tools=providers.Callable(
                lambda agent: lambda: agent().builtin_tools, agent_config
            ),
            permissions=permissions_config,
            data_reach=providers.Singleton(
                DataReach, registry=collection_registry, permissions=permission_settings
            ),
            scope=agent_edit_scope,
        ),
        providers.Singleton(SkillRoutes, skills=skills, agents=agents, scope=agent_edit_scope),
        providers.Singleton(
            HistoryRoutes,
            store=config_store,
            collections=config_collections,
            secrets=secret_extractor,
        ),
        providers.Singleton(
            WebhookRoutes, destinations=webhooks, poster=webhook_poster, secrets=secret_extractor
        ),
        providers.Singleton(GitRoutes, branches=config_branches, remote=config_remote),
        providers.Singleton(
            ConnectorRoutes,
            connectors=connectors,
            catalog=connector_catalog,
            board=connector_board,
            agents=agents,
            audience=audience,
            authorizer=connector_authorizer,
            tokens=connector_tokens,
            resolver=variable_resolver,
            probe=connector_probe,
            secrets=secret_extractor,
            code=code_connectors,
            variables=variable_catalog,
            groups=groups,
        ),
        providers.Singleton(
            VariableRoutes,
            variables=variable_catalog,
            resolver=variable_resolver,
            connectors=connector_catalog,
            settings=providers.Singleton(
                SettingsVariables,
                channels=channel_catalog,
                sso=providers.Callable(
                    lambda config: config.web.auth.providers if config.web.auth else [],
                    app_config,
                ),
            ),
        ),
        providers.Singleton(
            ConnectorAuthRoutes,
            authorizer=connector_authorizer,
            catalog=connector_catalog,
            public_url=app_config.provided.web.public_url,
            audience=audience,
            continuer=conversation_continuer,
        ),
        providers.Singleton(
            SettingsRoutes,
            config=aios_yaml,
            live=live_config,
            users=users,
            groups=groups,
            ids=ids,
            restart=restart,
            sessions=sessions,
            teams=teams,
            tokens=api_tokens,
            team_guard=team_guard,
        ),
        providers.Singleton(
            SettingsSectionRoutes, config=aios_yaml, collections=collection_overrides
        ),
        providers.Singleton(EmojiPreviewRoutes, config=live_config.provided.current),
        providers.Singleton(
            VoiceSettingsRoutes,
            variables=variable_catalog,
            resolver=variable_resolver,
            settings=transcription_settings,
            transcriber=transcriber,
            models=local_models,
            local=local_transcriber,
        ),
        providers.Singleton(
            SpeechSettingsRoutes,
            variables=variable_catalog,
            resolver=variable_resolver,
            settings=speech_settings,
            synthesizer=synthesizer,
        ),
        providers.Singleton(
            ImageSettingsRoutes,
            variables=variable_catalog,
            resolver=variable_resolver,
            settings=image_settings,
            generator=image_generator,
            models=local_image_models,
            local=local_image_generator,
        ),
        providers.Singleton(
            WebAuthSettingsRoutes,
            config=aios_yaml,
            identities=identities,
            maker=new_user_maker,
            seen=group_values_seen,
        ),
        providers.Singleton(FilesSettingsRoutes, config=aios_yaml, guard=file_root_guard),
        providers.Singleton(
            ChannelSettingsRoutes,
            config=aios_yaml,
            catalog=channel_catalog,
            values=channel_values,
            variables=variable_catalog,
            running=providers.Callable(
                lambda chat, send, hooks: [
                    *chat.names(),
                    *send.names(),
                    *(["webhook"] if hooks.enabled else []),
                ],
                channels,
                senders,
                webhook_poster,
            ),
        ),
        providers.Singleton(
            ClaudeSettingsRoutes,
            config=aios_yaml,
            variables=variable_catalog,
            resolver=variable_resolver,
            running_auth=providers.Callable(lambda agent: lambda: agent().auth, agent_config),
            sign_in_check=claude_sign_in_check,
        ),
        providers.Singleton(
            KnowledgeRoutes,
            collections=knowledge_collections,
            agents=agents,
            groups=groups,
            embeds=embeds,
            storages=storage_collection,
            status=knowledge.status,
            job=knowledge.job,
            search=knowledge.search,
            paths=knowledge.path_reader,
            extractors=knowledge.extractors,
            embedder=knowledge.embedder,
            audience=audience,
        ),
        providers.Singleton(
            StorageRoutes,
            storages=storage_collection,
            access=storages.access,
            files=storages.files,
            agents=agents,
            groups=groups,
            knowledge=knowledge_collections,
            artifacts=providers.Singleton(
                ReadableArtifacts, artifacts=artifact_store, conversations=conversations
            ),
            content=providers.Singleton(
                StorageWriteContent,
                text_mark=providers.Singleton(AiContentMark),
                image_mark=providers.Singleton(AiImageMark),
            ),
            remover=storages.remover,
            triggers=triggers,
            runner=trigger_runner,
            sync_state=storage_sync.state,
            sync_providers=storage_sync.providers_,
            sync_tokens=storage_sync.tokens,
            sign_ins=connector_tokens,
            users=users,
            running=storage_sync.sync,
        ),
        providers.Singleton(
            KnowledgeSettingsRoutes,
            variables=variable_catalog,
            resolver=variable_resolver,
            settings=knowledge.settings,
            embedder=knowledge.embedder,
            models=knowledge.models,
            local=knowledge.local,
        ),
        providers.Singleton(
            RunnerRoutes,
            runners=runners,
            registry=runner_registry,
            join=runner_join,
            users=users,
            groups=groups,
            public_url=app_config.provided.web.public_url,
        ),
        providers.Singleton(
            RunnerHookRoutes,
            join=runner_join,
            registry=runner_registry,
            dist_dir=runner_dist,
            public_url=app_config.provided.web.public_url,
        ),
    )
    server = providers.Singleton(
        WebServer,
        auth=auth,
        routes=routes,
        restart=restart,
        port=app_config.provided.web.port,
        audit=audit,
        security=providers.Singleton(
            SecurityHeaders, public_url=app_config.provided.web.public_url
        ),
        limiter=providers.Singleton(
            RateLimiter,
            config=providers.Callable(lambda live: lambda: live.current().rate_limits, live_config),
            address=client_address,
            groups=providers.Singleton(GroupLimits, groups=groups),
        ),
    )
