import asyncio
from pathlib import Path

from aiohttp import web
from aiohttp.test_utils import TestClient, TestServer

from aios.agents.data_reach import DataReach
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.config_change_checks import ConfigChangeChecks
from aios.approvals.connector_change_approver import ConnectorChangeApprover
from aios.approvals.file_root_guard import FileRootGuard
from aios.approvals.permission_settings import PermissionSettings
from aios.approvals.trigger_write_approver import TriggerWriteApprover
from aios.audit.audit_policy import AuditPolicy
from aios.audit.audit_trail import AuditTrail
from aios.audit.audited_document_store import AuditedDocumentStore
from aios.backup.backup_archive import BackupArchive
from aios.backup.backup_cipher import BackupCipher
from aios.backup.backup_extractor import BackupExtractor
from aios.backup.backup_maker import BackupMaker
from aios.backup.backup_roots import BackupRoots
from aios.backup.pending_restore import PendingRestore
from aios.budgets.budget_calendar import BudgetCalendar
from aios.budgets.budget_extensions import BudgetExtensions
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_policy import BudgetPolicy
from aios.channels.channel_catalog import ChannelCatalog
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.channel_values import ChannelValues
from aios.channels.embed.embed_channel import EmbedChannel
from aios.channels.slack.slack_channel_type import SlackChannelType
from aios.channels.web.web_channel import WebChannel
from aios.channels.web.web_channel_type import WebChannelType
from aios.channels.web.web_event_hub import WebEventHub
from aios.cleanup.approval_cleanup import ApprovalCleanup
from aios.cleanup.cleanup_job import CleanupJob
from aios.cleanup.cleanup_state_file import CleanupStateFile
from aios.common.secret_scanner import SecretScanner
from aios.config.app_config_loader import AppConfigLoader
from aios.config.channel_config import ChannelConfig
from aios.config.live_app_config import LiveAppConfig
from aios.config.rate_limit_config import RateLimitConfig
from aios.config.store_config import TEMPLATES
from aios.config.triggers_config import TriggersConfig
from aios.config.web_auth_config import WebAuthConfig
from aios.config.web_config import WebConfig
from aios.config.workflows_config import WorkflowsConfig
from aios.connectors.code_connector_library import CodeConnectorLibrary
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_authorizer import ConnectorAuthorizer
from aios.connectors.connector_status_board import ConnectorStatusBoard
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.oauth_client import OAuthClient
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
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_deleter import ConversationDeleter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.gateway import Gateway
from aios.conversations.image_normalizer import ImageNormalizer
from aios.conversations.image_store import ImageStore
from aios.conversations.message_recorder import MessageRecorder
from aios.conversations.thread_opener import ThreadOpener
from aios.conversations.turn_canceller import TurnCanceller
from aios.disk.folder_explorer import FolderExplorer
from aios.engine.agent_engine import AgentEngine
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.entities.budgets.budget_extension import BudgetExtension
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.embeds.embed import Embed
from aios.entities.goals.goal import Goal
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_version import MemoryVersion
from aios.entities.skills.skill import Skill
from aios.entities.tokens.api_token import ApiToken
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.users.appearance import Appearance
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.permission import Permission
from aios.entities.users.web_passkey import WebPasskey
from aios.entities.users.web_password import WebPassword
from aios.entities.users.web_session import WebSession
from aios.entities.users.web_totp import WebTotp
from aios.entities.variables.variable import Variable
from aios.entities.webhooks.webhook_destination import WebhookDestination
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.entities.workflows.workflow_samples import WorkflowSamples
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_book import GoalBook
from aios.goals.goal_links import GoalLinks
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.imaging.azure_openai_image_generator import AzureOpenAiImageGenerator
from aios.imaging.gemini_image_generator import GeminiImageGenerator
from aios.imaging.image_settings import ImageSettings
from aios.imaging.local_image_generator import LocalImageGenerator
from aios.imaging.local_image_models import LocalImageModels
from aios.imaging.selected_image_generator import SelectedImageGenerator
from aios.knowledge.azure_openai_embedder import AzureOpenAiEmbedder
from aios.knowledge.embedding_models import EmbeddingModels
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.knowledge.local_embedder import LocalEmbedder
from aios.knowledge.openai_embedder import OpenAiEmbedder
from aios.knowledge.selected_embedder import SelectedEmbedder
from aios.knowledge.voyage_embedder import VoyageEmbedder
from aios.logs.log_reader import LogReader
from aios.messaging.sender_directory import SenderDirectory
from aios.messaging.signal.signal_channel_type import SignalChannelType
from aios.messaging.webhook.webhook_poster import WebhookPoster
from aios.messaging.webhook.webhook_template import WebhookTemplate
from aios.shell.shell_launcher import ShellLauncher
from aios.storage.agent_access import AgentAccess
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.storage.collection_registry import CollectionRegistry
from aios.storage.configurable_collections import ConfigurableCollections
from aios.storage.in_memory_append_log import InMemoryAppendLog
from aios.storages.readable_artifacts import ReadableArtifacts
from aios.storages.sync.drive_sync_provider import DriveSyncProvider
from aios.storages.sync.graph_sync_provider import GraphSyncProvider
from aios.storages.sync.storage_sync import StorageSync
from aios.storages.sync.sync_providers import SyncProviders
from aios.storages.sync.sync_state_file import SyncStateFile
from aios.store.store_installer import StoreInstaller
from aios.store.store_installs import StoreInstalls
from aios.store.store_merge import StoreMerge
from aios.store.store_source_reader import StoreSourceReader
from aios.store.store_sources import StoreSources
from aios.store.store_update_check import StoreUpdateCheck
from aios.store.store_update_state_file import StoreUpdateStateFile
from aios.store.store_update_watch import StoreUpdateWatch
from aios.store.store_updater import StoreUpdater
from aios.store.text_merge import TextMerge
from aios.synthesis.azure_openai_synthesizer import AzureOpenAiSynthesizer
from aios.synthesis.openai_synthesizer import OpenAiSynthesizer
from aios.synthesis.selected_synthesizer import SelectedSynthesizer
from aios.synthesis.speech_settings import SpeechSettings
from aios.tokens.api_tokens import ApiTokens
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.ai_image_mark import AiImageMark
from aios.tools.message_recipients import MessageRecipients
from aios.tools.message_routes import MessageRoutes
from aios.tools.storage_write_content import StorageWriteContent
from aios.transcription.azure_openai_transcriber import AzureOpenAiTranscriber
from aios.transcription.local_models import LocalModels
from aios.transcription.local_transcriber import LocalTranscriber
from aios.transcription.openai_transcriber import OpenAiTranscriber
from aios.transcription.selected_transcriber import SelectedTranscriber
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.triggers.trigger_runner import TriggerRunner
from aios.triggers.trigger_timing import TriggerTiming
from aios.triggers.trigger_webhook_tokens import TriggerWebhookTokens
from aios.updates.aios_update_state_file import AiosUpdateStateFile
from aios.updates.aios_update_watch import AiosUpdateWatch
from aios.usage.usage_log import UsageLog
from aios.usage.usage_statistics import UsageStatistics
from aios.users.activation_notifier import ActivationNotifier
from aios.users.group_limits import GroupLimits
from aios.users.permission_audience import PermissionAudience
from aios.users.team_guard import TeamGuard
from aios.users.voice_gate import VoiceGate
from aios.variables.encrypted_fields import EncryptedFields
from aios.variables.secret_box import SecretBox
from aios.variables.secret_extractor import SecretExtractor
from aios.variables.secrets_key_rotation import SecretsKeyRotation
from aios.variables.secrets_key_source import SecretsKeySource
from aios.variables.variable_catalog import VariableCatalog
from aios.variables.variable_field_state import VariableFieldState
from aios.variables.variable_resolver import VariableResolver
from aios.web.agent_change_approver import AgentChangeApprover
from aios.web.agent_edit_scope import AgentEditScope
from aios.web.aios_yaml_file import AiosYamlFile
from aios.web.api_docs.openapi_builder import OpenApiBuilder
from aios.web.approval_file_reader import ApprovalFileReader
from aios.web.approval_json import ApprovalJson
from aios.web.audio_transcription import MAX_AUDIO_BYTES, AudioTranscription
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
from aios.web.mcp.mcp_tools import McpTools
from aios.web.rate.rate_limiter import RateLimiter
from aios.web.restart_request import RestartRequest
from aios.web.routes.activation_routes import ActivationRoutes
from aios.web.routes.agent_routes import AgentRoutes
from aios.web.routes.aios_update_routes import AiosUpdateRoutes
from aios.web.routes.allow_rule_routes import AllowRuleRoutes
from aios.web.routes.api_docs_routes import ApiDocsRoutes
from aios.web.routes.appearance_routes import AppearanceRoutes
from aios.web.routes.approval_routes import ApprovalRoutes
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
from aios.web.routes.goal_routes import GoalRoutes
from aios.web.routes.history_routes import HistoryRoutes
from aios.web.routes.image_settings_routes import ImageSettingsRoutes
from aios.web.routes.knowledge_routes import KnowledgeRoutes
from aios.web.routes.knowledge_settings_routes import KnowledgeSettingsRoutes
from aios.web.routes.language_routes import LanguageRoutes
from aios.web.routes.log_routes import LogRoutes
from aios.web.routes.login_routes import LoginRoutes
from aios.web.routes.mcp_routes import McpRoutes
from aios.web.routes.memory_auto_apply_routes import MemoryAutoApplyRoutes
from aios.web.routes.memory_consolidation_routes import MemoryConsolidationRoutes
from aios.web.routes.memory_routes import MemoryRoutes
from aios.web.routes.passkey_routes import PasskeyRoutes
from aios.web.routes.password_routes import PasswordRoutes
from aios.web.routes.reach_routes import ReachRoutes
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
from aios.web.settings_variables import SettingsVariables
from aios.web.skill_change_approver import SkillChangeApprover
from aios.web.speech_synthesis import SpeechSynthesis
from aios.web.web_auth import WebAuth
from aios.web.web_identity import WebIdentity
from aios.web.web_identity_factory import WebIdentityFactory
from aios.web.web_server import HEADER_LIMITS, WebServer
from aios.workflows.agent_step_runner import AgentStepRunner
from aios.workflows.approve_step_runner import ApproveStepRunner
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_factory import RunFactory
from aios.workflows.run_places import RunPlaces
from aios.workflows.step_tester import StepTester
from aios.workflows.workflow_checker import WorkflowChecker
from aios.workflows.workflow_executor import WorkflowExecutor
from aios.workflows.workflow_runner import WorkflowRunner
from aios.workflows.workflow_templates import WorkflowTemplates
from tests.agents.agent_world import AgentWorld
from tests.config_repo.repo_world import RepoWorld
from tests.connectors.fake_connector_probe import FakeConnectorProbe
from tests.fakes.fake_channel import FakeChannel
from tests.fakes.fake_channel_type import FakeChannelType
from tests.fakes.fake_diffusion_engine import FakeDiffusionEngine, fake_image_fetch
from tests.fakes.fake_image_generator import FakeImageGenerator
from tests.fakes.fake_release_source import FakeReleases
from tests.fakes.fake_sender import FakeSender
from tests.fakes.fake_synthesizer import FakeSynthesizer
from tests.fakes.fake_transcriber import FakeTranscriber
from tests.fakes.fake_whisper_engine import FakeWhisperEngine, fake_fetch
from tests.fakes.mail_world import mail_channel_type
from tests.fakes.recording_store_update_notifier import RecordingStoreUpdateNotifier
from tests.fakes.world import World
from tests.knowledge.knowledge_world import KnowledgeWorld
from tests.storages.sync.fake_token_source import FakeTokenSource
from tests.web.fake_claude_sign_in_check import FakeClaudeSignInCheck

EXAMPLES = Path(__file__).parents[2] / "examples" / "code-connectors"
PUBLIC_URL = "https://ai-os.example.com"
"""Where the console is reached, as passkeys are bound to it."""
ALICE = "alice@example.com"
BOB = "bob@example.com"


class HeaderIdentity(WebIdentity):
    """The test's stand-in for Access: the email is whatever `X-Test-Email` says."""

    async def email_of(self, request: web.Request) -> str | None:
        return request.headers.get("X-Test-Email")


class Console:
    """A web console over a `World`: Alice (owner) and Bob (member) both have
    a web account. Use as `async with Console(tmp_path) as c:`.

    With `auth` for the console's own login (pick, password), requests are told
    apart by the session cookie instead of `X-Test-Email`."""

    def __init__(
        self,
        tmp_path: Path,
        engine: AgentEngine | None = None,
        transcriber: FakeTranscriber | None = None,
        synthesizer: FakeSynthesizer | None = None,
        max_audio_bytes: int = MAX_AUDIO_BYTES,
        auth: WebAuthConfig | None = None,
        new_users: tuple[str, list[str]] | None = None,
        rate_limits: RateLimitConfig | None = None,
        mcp_wait_seconds: float = 600.0,
    ) -> None:
        self.tmp_path = tmp_path
        self.mcp_wait_seconds = mcp_wait_seconds
        self.auth = auth
        self.new_users = new_users
        self.rate_limits = rate_limits
        self.now = 0.0
        """The rate limiter's clock, in seconds; tests move it."""
        """Behind the test proxy: (group, domains) for addresses nobody has yet."""
        self.transcriber = transcriber or FakeTranscriber()
        self.transcription = AudioTranscription(self.transcriber, max_audio_bytes)
        self.synthesizer = synthesizer or FakeSynthesizer()
        self.speech = SpeechSynthesis(self.synthesizer)
        self.world = World(engine=engine)
        self.hub = WebEventHub()
        self.channel = WebChannel(self.world.ids)
        self.embed_channel = EmbedChannel(self.world.ids)
        self.slack = FakeChannel("slack")
        self.signal = FakeSender("signal")
        self.recorder = MessageRecorder(
            self.world.log, self.world.clock, self.world.ids, [self.hub]
        )
        self.images = ImageStore(self.world.store, ImageNormalizer(), self.world.ids)
        self.artifacts = ArtifactStore(self.world.store)
        self.approval_files = ApprovalFileReader(ConversationFiles(self.artifacts, self.images))
        self.restart = RestartRequest()
        self.sign_in_check = FakeClaudeSignInCheck({"sk-ant-good"})
        self.triggers_config = TriggersConfig()

    async def grant(self, group_id: str, *permissions: Permission) -> None:
        """Gives a group more rights, as the console's group editor would."""
        group = self.world.groups.get(group_id)
        assert group is not None
        await self.world.groups.put(
            group.model_copy(update={"permissions": group.permissions | set(permissions)})
        )

    async def __aenter__(self) -> "Console":
        w = self.world
        await w.setup()
        await w.users.put(
            w.alice.model_copy(
                update={
                    "accounts": [*w.alice.accounts, ChannelAccount(channel="web", address=ALICE)]
                }
            )
        )
        await w.users.put(
            w.bob.model_copy(
                update={
                    "accounts": [*w.bob.accounts, ChannelAccount(channel="web", address=BOB)],
                    "group_ids": ["member"],
                }
            )
        )
        channels = ChannelDirectory(
            {
                "web": lambda: self.channel,
                "embed": lambda: self.embed_channel,
                "slack": lambda: self.slack,
            },
            ["web", "embed", "slack"],
        )
        canceller = TurnCanceller()
        gateway = Gateway(
            w.users,
            w.authorizer,
            w.resolver,
            self.recorder,
            ConversationLockManager(),
            canceller,
            w.engine,
            channels,
            w.approval_service,
            [self.hub],
            images=self.images,
            documents=DocumentKeeper(self.artifacts, self.recorder, w.clock, w.ids),
        )
        deleter = ConversationDeleter(w.conversations, self.recorder, canceller, images=self.images)
        self.triggers: Collection[Trigger] = Collection(
            CollectionDefinition(name="triggers", entity=Trigger), w.store
        )
        self.trigger_runs = TriggerRunLog(
            Collection(CollectionDefinition(name="trigger-runs", entity=TriggerRun), w.store),
            w.clock,
            w.ids,
        )
        self.workflows: Collection[Workflow] = Collection(
            CollectionDefinition(name="workflows", entity=Workflow), w.store
        )
        self.workflow_runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-runs", entity=WorkflowRun), w.store
        )
        self.memories: Collection[Memory] = Collection(
            CollectionDefinition(
                name="memories",
                entity=Memory,
                agent_access=AgentAccess.WRITE,
                agent_writes_need_approval=False,
                write_permission=Permission.MANAGE_SHARED_MEMORIES,
                owner_field="user_id",
                team_field="team_id",
            ),
            w.store,
        )
        self.usage = UsageLog(InMemoryAppendLog())
        self.usage_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.budget_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.budget_extensions: Collection[BudgetExtension] = Collection(
            CollectionDefinition(name="budget-extensions", entity=BudgetExtension),
            AuditedDocumentStore(
                w.store, self.budget_trail, {"budget-extensions": AuditPolicy(show_values=True)}
            ),
        )
        # Goals, audited as in ai-os, so a board move shows in the trail.
        self.goal_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.goals: Collection[Goal] = Collection(
            CollectionDefinition(name="goals", entity=Goal),
            AuditedDocumentStore(
                w.store,
                self.goal_trail,
                {
                    "goals": AuditPolicy(
                        show_values=True,
                        ignored_fields=frozenset(
                            {"log", "updated_at", "ended_at", "next_check_at", "overdue_noticed_at"}
                        ),
                    )
                },
            ),
        )
        self.goal_access = GoalAccess(w.authorizer)
        self.goal_owners = GoalOwnerCheck(
            MessageRecipients(w.users, w.teams), w.authorizer, w.users
        )
        self.goal_book = GoalBook(
            self.goals, w.clock, w.ids, GoalLinks(w.conversations, self.workflow_runs), w.resolver
        )
        budget_calendar = BudgetCalendar(w.clock, lambda: "Europe/Zurich")
        self.budget_ledger = BudgetLedger(self.usage, w.users, budget_calendar)
        self.budget_extension_service = BudgetExtensions(
            self.budget_extensions, budget_calendar, w.ids
        )
        self.shell_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self._channel_task = asyncio.create_task(self.channel.start(gateway, w.approval_service))
        self._embed_task = asyncio.create_task(
            self.embed_channel.start(gateway, w.approval_service)
        )
        self.config_file = self.tmp_path / "config.yaml"
        self.config_file.write_text("channels: [web]\n")
        self.live_config = LiveAppConfig(AppConfigLoader(self.config_file).load())
        log_file = self.tmp_path / "aios.log"
        log_file.write_text("2099-01-01 00:00:00,000 ERROR aios.x boom\n")
        self.agent_world = AgentWorld(self.tmp_path)
        board = ConnectorStatusBoard(w.clock)
        self.skill_store: Collection[Skill] = Collection(
            CollectionDefinition(name="skills", entity=Skill), w.store
        )
        await self.skill_store.put(
            Skill(id="message-style", description="Voice.", content="Write as the user.\n")
        )
        self.skills = SkillCatalog(self.skill_store)
        aw = self.agent_world
        self.probe = FakeConnectorProbe(board)
        variables: Collection[Variable] = Collection(
            CollectionDefinition(name="variables", entity=Variable), w.store
        )
        self.key_source = SecretsKeySource(
            "a test key, long enough for one", None, self.tmp_path / "secrets.key"
        )
        box = SecretBox(self.key_source.current(), self.key_source.previous())
        self.secrets_box = box
        self.backup_cipher = BackupCipher(box)
        self.secrets_rotation = SecretsKeyRotation(
            box,
            self.key_source,
            [
                EncryptedFields(
                    collection=variables,
                    fields=("value",),
                    label="variable",
                    applies=lambda v: v.secret,
                )
            ],
            AuditTrail(InMemoryAppendLog(), w.clock),
        )
        self.variables = VariableCatalog(variables, box, w.clock)
        self.variable_resolver = VariableResolver(variables, box, self.tmp_path / "variable-files")
        self.voice_settings = TranscriptionSettings(self.variable_resolver)
        self.voice_models = LocalModels(self.tmp_path / "models" / "whisper", fake_fetch)
        self.whisper = FakeWhisperEngine()
        self.local_transcriber = LocalTranscriber(
            self.voice_settings, self.voice_models, self.whisper
        )
        self.voice_transcriber = SelectedTranscriber(
            self.voice_settings,
            self.local_transcriber,
            OpenAiTranscriber(self.voice_settings),
            AzureOpenAiTranscriber(self.voice_settings),
        )
        self.speech_settings = SpeechSettings(self.variable_resolver, self.voice_settings)
        self.speech_synthesizer = SelectedSynthesizer(
            self.speech_settings,
            OpenAiSynthesizer(self.speech_settings),
            AzureOpenAiSynthesizer(self.speech_settings),
        )
        # VoiceRoutes speaks through the injected fake, like it transcribes through one.
        self.voice = VoiceRoutes(self.transcription, self.speech, self.speech_settings)
        self.image_settings = ImageSettings(self.variable_resolver)
        # OpenAI's place holds a fake that is there once a key is: no picture is
        # ever drawn by a real service in a test.
        self.openai_images = FakeImageGenerator(available=False)
        self.image_models = LocalImageModels(self.tmp_path / "models" / "images", fake_image_fetch)
        self.diffusion = FakeDiffusionEngine()
        self.local_images = LocalImageGenerator(
            self.image_settings, self.image_models, self.diffusion
        )
        self.image_generator = SelectedImageGenerator(
            self.image_settings,
            {
                "local": self.local_images,
                "openai": self.openai_images,
                "azure": AzureOpenAiImageGenerator(self.image_settings),
                "gemini": GeminiImageGenerator(self.image_settings),
            },
        )
        self.webhooks: Collection[WebhookDestination] = Collection(
            CollectionDefinition(name="webhooks", entity=WebhookDestination), w.store
        )
        self.tokens = ConnectorTokens(
            Collection(
                CollectionDefinition(name="connector-tokens", entity=ConnectorToken), w.store
            ),
            box,
        )
        aw.connectors._tokens = self.tokens
        authorizer = ConnectorAuthorizer(aw.connectors, self.tokens, OAuthClient(), w.clock)
        self.mountinfo = self.tmp_path / "mountinfo"
        self.vault = self.tmp_path / "vault"
        self.vault.mkdir()
        (self.tmp_path / "data").mkdir()
        self.mountinfo.write_text(
            f"1 0 0:1 / / rw - overlay overlay rw\n"
            f"2 1 0:2 / {self.vault} rw - fakeowner x rw\n"
            f"3 1 0:3 / {self.tmp_path / 'data'} rw - fakeowner x rw\n"
        )
        self.collection_overrides = ConfigurableCollections()
        self.collection_overrides.apply(self.memories.definition)
        self.permissions = PermissionSettings(
            lambda: self.live_config.current().permissions, aw.store, self.collection_overrides
        )
        self.data_registry = CollectionRegistry([*w.registry.all(), self.memories])
        self.fake_type = FakeChannelType()
        self.channel_catalog = ChannelCatalog(
            [
                SlackChannelType(self.transcriber, VoiceGate(w.users, w.authorizer)),
                WebChannelType(self.channel),
                SignalChannelType(),
                mail_channel_type(w, self.tmp_path),
                self.fake_type,
            ],
            {"web": ChannelConfig()},
            ChannelValues(self.variable_resolver),
        )
        self.repo_world = RepoWorld(self.tmp_path / "repo")
        self.store_sources = StoreSources(
            self.tmp_path / "store",
            # Without the default source: the tests stay off GitHub.
            lambda: [s for s in self.live_config.current().store.sources if s.url != TEMPLATES],
            StoreSourceReader(),
        )
        self.repo_world.repo.init()
        self.store_installer = StoreInstaller(
            self.repo_world.store,
            aw.agents,
            self.skills,
            aw.connector_store,
            self.triggers,
            self.variables,
            w.ids,
            w.clock,
            StoreInstalls(self.repo_world.store, w.clock),
            SecretExtractor(self.variables, self.variable_resolver),
            self.collection_overrides,
            self.workflows,
        )
        self.store_updater = StoreUpdater(
            self.store_sources, self.store_installer, StoreMerge(TextMerge())
        )
        self.store_notices = RecordingStoreUpdateNotifier()
        self.store_watch = StoreUpdateWatch(
            self.store_sources,
            StoreUpdateCheck(self.store_installer),
            self.store_updater,
            VariableFieldState(self.variable_resolver),
            self.store_notices,
            StoreUpdateStateFile(self.tmp_path / "store-updates.json"),
            w.clock,
            lambda: self.live_config.current().store_updates,
            lambda: self.live_config.current().timezone,
        )
        self.aios_releases = FakeReleases()
        self.aios_notices = RecordingStoreUpdateNotifier()
        self.aios_watch = AiosUpdateWatch(
            self.aios_releases,
            self.aios_notices,
            AiosUpdateStateFile(self.tmp_path / "aios-updates.json"),
            w.clock,
            lambda: self.live_config.current().aios_updates,
            lambda: self.live_config.current().timezone,
            "2.4.0",
        )
        self.cleanup_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.cleanup_job = CleanupJob(
            [ApprovalCleanup(w.approvals)],
            CleanupStateFile(self.tmp_path / "cleanup.json"),
            self.cleanup_trail,
            w.clock,
            lambda: self.live_config.current().cleanup,
            lambda: self.live_config.current().timezone,
        )
        self.memory_versions: Collection[MemoryVersion] = Collection(
            CollectionDefinition(name="memory-versions", entity=MemoryVersion), w.store
        )
        self.memory_passes: Collection[ConsolidationPass] = Collection(
            CollectionDefinition(name="memory-consolidations", entity=ConsolidationPass), w.store
        )
        self.memory_trail = AuditTrail(InMemoryAppendLog(), w.clock)
        self.consolidation_applier = ConsolidationApplier(
            self.memories,
            self.memory_versions,
            self.memory_passes,
            self.memory_trail,
            w.clock,
            w.ids,
        )
        consolidation_turn = ConsolidationTurn(
            w.conversations, RunPlaces(channels), w.resolver, gateway, deleter
        )
        self.consolidation_job = ConsolidationJob(
            w.users,
            w.authorizer,
            UserConsolidation(
                self.memory_passes,
                ConsolidationInput(
                    w.conversations, self.recorder, self.memories, w.users, SecretScanner()
                ),
                ConsolidationPrompt(),
                consolidation_turn,
                ConsolidationPlanParser(),
                ConsolidationDecider(SecretScanner(), w.ids),
                self.consolidation_applier,
                ConsolidationSummary(ThreadOpener(channels)),
                w.clock,
                w.ids,
            ),
            consolidation_turn,
            ConsolidationRetention(self.memory_passes, self.memory_versions),
            ConsolidationStateFile(self.tmp_path / "memory-consolidation.json"),
            w.clock,
            lambda: self.live_config.current().memory_consolidation,
            lambda: self.live_config.current().timezone,
        )
        console_users = ConsoleUsers(w.users, w.authorizer)
        self.audience = PermissionAudience(w.authorizer)
        self.workflows_config = WorkflowsConfig()
        self.workflow_samples: Collection[WorkflowSamples] = Collection(
            CollectionDefinition(name="workflow-samples", entity=WorkflowSamples), w.store
        )
        templates = WorkflowTemplates()
        places = RunPlaces(channels)
        run_conversation = RunConversation(
            places, w.resolver, self.recorder, ConversationDelivery(channels)
        )
        factory = RunFactory(
            self.workflows,
            self.audience,
            w.authorizer,
            w.ids,
            w.clock,
            lambda: self.workflows_config,
        )
        step_runners = [
            AgentStepRunner(gateway, aw.agents, self.audience, places, templates),
            ApproveStepRunner(w.approval_service, run_conversation, templates),
        ]
        self.workflow_tester = StepTester(step_runners, templates, w.clock, w.ids)
        self.workflow_runner = WorkflowRunner(
            self.workflow_runs,
            factory,
            WorkflowExecutor(
                self.workflow_runs,
                w.users,
                step_runners,
                factory,
                run_conversation,
                templates,
                w.clock,
                lambda: self.workflows_config,
            ),
            w.clock,
            lambda: self.workflows_config,
        )
        self.passwords = WebPasswords(
            Collection(CollectionDefinition(name="web-passwords", entity=WebPassword), w.store),
            PasswordHasher(),
            w.clock,
        )
        self.totps = WebTotps(
            Collection(CollectionDefinition(name="web-totps", entity=WebTotp), w.store),
            SecretBox("a test key, long enough for one"),
            w.clock,
        )
        self.password_throttle = LoginThrottle(w.clock)
        self.web_sessions: Collection[WebSession] = Collection(
            CollectionDefinition(name="web-sessions", entity=WebSession), w.store
        )
        self.sessions = WebSessions(self.web_sessions, w.clock)
        self.api_token_store: Collection[ApiToken] = Collection(
            CollectionDefinition(name="api-tokens", entity=ApiToken), w.store
        )
        self.api_tokens = ApiTokens(self.api_token_store, w.clock)
        self.trigger_tokens = TriggerWebhookTokens(self.api_tokens)
        maker = NewUserMaker(w.users, w.groups, w.ids)
        self.group_values_seen = GroupValuesSeen()
        messenger = CodeMessenger(
            channels, SenderDirectory({"signal": lambda: self.signal}, ["signal"])
        )
        self.passkeys = WebPasskeys(
            Collection(CollectionDefinition(name="web-passkeys", entity=WebPasskey), w.store),
            w.clock,
        )
        second = SecondStep(
            self.totps,
            SecondStepTickets(w.clock),
            SignInCodes(w.clock),
            messenger,
            self.password_throttle,
        )
        self.identities = WebIdentityFactory(
            self.sessions,
            console_users,
            [
                PickLogin(console_users),
                PasswordLogin(console_users, self.passwords, self.password_throttle, second),
                ChatCodeLogin(
                    console_users, SignInCodes(w.clock), messenger, LoginThrottle(w.clock)
                ),
                SsoLogin(
                    console_users,
                    SsoAttempts(w.clock),
                    OidcClient(),
                    self.variable_resolver,
                    maker,
                    GroupSync(w.users, w.groups),
                    self.group_values_seen,
                    team_sync=TeamSync(w.users, w.teams),
                    second=second,
                ),
                PasskeyLogin(console_users, self.passkeys, PUBLIC_URL),
            ],
        )
        login = self.identities.login_for(self.auth)
        chat = ConversationChat(w.users, self.recorder, self.hub, w.approvals, self.images)
        self.embeds: Collection[Embed] = Collection(
            CollectionDefinition(name="embeds", entity=Embed), w.store
        )
        self.knowledge = KnowledgeWorld(
            self.tmp_path, w.store, w.conversations, self.audience, w.clock, embeds=self.embeds
        )
        self.embed_access = EmbedAccess(
            self.embeds, aw.agents, self.audience, w.authorizer, w.users, self.knowledge.access
        )
        knowledge_settings = KnowledgeSettings(self.variable_resolver)
        knowledge_models = EmbeddingModels(self.tmp_path / "data" / "models" / "knowledge")
        knowledge_local = LocalEmbedder(knowledge_settings, knowledge_models)
        identity = (
            self.identities.create(WebConfig(auth=self.auth, public_url=PUBLIC_URL))
            if login
            else HeaderIdentity()
        )
        self.sync_tokens = FakeTokenSource()
        self.sync_tokens.signed_in = set()  # a sync started here fails at once, offline
        self.sync_state = SyncStateFile(self.knowledge.storages.paths)
        self.sync_providers = SyncProviders([GraphSyncProvider(), DriveSyncProvider()])
        self.storage_sync = StorageSync(
            self.knowledge.storages.storages,
            self.knowledge.storages.files,
            self.sync_providers,
            self.sync_tokens,  # type: ignore[arg-type]
            self.sync_state,
            w.clock,
        )
        self.trigger_runner = TriggerRunner(
            w.users, ThreadOpener(channels), gateway, runs=self.trigger_runs, sync=self.storage_sync
        )
        agent_scope = AgentEditScope(
            aw.agents,
            aw.connectors,
            w.groups,
            PermissionAudience(w.authorizer),
            self.permissions,
            self.data_registry,
        )
        w.approver_checks.extend(
            [
                AgentChangeApprover(aw.agents, agent_scope, w.authorizer),
                SkillChangeApprover(aw.agents, agent_scope, w.authorizer),
                ConnectorChangeApprover(w.authorizer),
                TriggerWriteApprover(w.authorizer, self.triggers),
            ]
        )
        self.config_checks = ConfigChangeChecks(w.authorizer, w.approver_checks)  # type: ignore[arg-type]
        server = WebServer(
            WebAuth(
                identity,
                w.users,
                w.authorizer,
                login_page=login is not None,
                new_users=NewUserPolicy(maker, *self.new_users, "header")
                if self.new_users
                else None,
                embeds=EmbedAuth(
                    self.api_tokens, login, console_users, self.embed_access, w.authorizer
                )
                if login
                else None,
                tokens=self.api_tokens,
            ),
            [
                LoginRoutes(
                    login,
                    self.sessions,
                    30,
                    idle_minutes=self.auth.idle_minutes if self.auth else None,
                ),
                SessionRoutes(self.sessions, w.users, login is not None),
                TokenRoutes(self.api_tokens, w.users, self.usage_trail, w.authorizer),
                McpRoutes(
                    McpTools(
                        gateway,
                        w.resolver,
                        self.recorder,
                        self.channel,
                        aw.agents,
                        self.audience,
                        wait_seconds=self.mcp_wait_seconds,
                    )
                ),
                PasswordRoutes(
                    self.passwords, w.users, w.authorizer, self.sessions, self.totps, self.passkeys
                ),
                TotpRoutes(self.totps, self.password_throttle),
                PasskeyRoutes(self.passkeys, PUBLIC_URL, messenger),
                AppearanceRoutes(
                    Collection(CollectionDefinition(name="appearances", entity=Appearance), w.store)
                ),
                LanguageRoutes(w.users),
                ReachRoutes(
                    w.users,
                    ThreadOpener(channels),
                    MessageRoutes(SenderDirectory({"signal": lambda: self.signal}, ["signal"])),
                ),
                SecurityRoutes(self.secrets_rotation, self.key_source),
                BackupRoutes(
                    BackupMaker(
                        BackupArchive(BackupRoots.single(self.tmp_path / "data")),
                        self.backup_cipher,
                        w.clock,
                    ),
                    self.backup_cipher,
                    BackupExtractor(),
                    PendingRestore(self.tmp_path / "data"),
                    BackupRoots.single(self.tmp_path / "data"),
                ),
                DiskRoutes(FolderExplorer(BackupRoots.single(self.tmp_path / "data"))),
                LogRoutes(LogReader(log_file), w.clock),
                ConversationRoutes(
                    w.conversations,
                    w.users,
                    w.resolver,
                    self.recorder,
                    self.channel,
                    chat,
                    deleter,
                    aw.agents,
                    self.audience,
                    w.teams,
                ),
                TeamRoutes(
                    w.teams,
                    w.users,
                    self.memories,
                    w.conversations,
                    TeamGuard(w.users, w.authorizer),
                ),
                GoalRoutes(
                    self.goals,
                    self.goal_book,
                    self.goal_access,
                    self.goal_owners,
                    self.trigger_runs,
                    w.users,
                    w.conversations,
                    aw.store,
                    w.teams,
                ),
                ConversationGoalRoutes(
                    w.conversations, self.goals, self.goal_book, self.goal_access
                ),
                EmbedSignInRoutes(
                    self.embed_access,
                    EmbedHandoffs(self.api_tokens, login, self.sessions, w.clock)
                    if login
                    else None,
                    self.api_tokens,
                    self.usage_trail,
                ),
                EmbedChatRoutes(
                    self.embed_access,
                    w.conversations,
                    w.resolver,
                    self.embed_channel,
                    chat,
                    w.approvals,
                    w.approval_service,
                    EmbedContextReader(),
                    self.approval_files,
                    self.transcription,
                ),
                EmbedPageRoutes(self.embed_access, self.tmp_path / "static"),
                EmbedSettingsRoutes(
                    self.embeds,
                    aw.agents,
                    w.groups,
                    login is not None,
                    w.users,
                    self.embed_access,
                    GuestAccounts(w.users),
                    self.knowledge.access,
                    tokens=self.api_tokens,
                ),
                KnowledgeRoutes(
                    self.knowledge.collections,
                    aw.agents,
                    w.groups,
                    self.embeds,
                    self.knowledge.storages.storages,
                    self.knowledge.status,
                    self.knowledge.job,
                    self.knowledge.search,
                    self.knowledge.path_reader,
                    self.knowledge.extractors,
                    self.knowledge.embedder,
                    self.audience,
                ),
                StorageRoutes(
                    self.knowledge.storages.storages,
                    self.knowledge.storages.access,
                    self.knowledge.storages.files,
                    aw.agents,
                    w.groups,
                    self.knowledge.collections,
                    ReadableArtifacts(self.artifacts, w.conversations),
                    StorageWriteContent(AiContentMark(), AiImageMark()),
                    self.knowledge.storages.remover,
                    self.triggers,
                    self.trigger_runner,
                    self.sync_state,
                    self.sync_providers,
                    self.sync_tokens,  # type: ignore[arg-type]
                    self.storage_sync,
                    users=w.users,
                ),
                KnowledgeSettingsRoutes(
                    self.variables,
                    self.variable_resolver,
                    knowledge_settings,
                    SelectedEmbedder(
                        knowledge_settings,
                        knowledge_local,
                        OpenAiEmbedder(knowledge_settings),
                        AzureOpenAiEmbedder(knowledge_settings),
                        VoyageEmbedder(knowledge_settings),
                    ),
                    knowledge_models,
                    knowledge_local,
                ),
                AgentRoutes(
                    aw.agents,
                    self.skills,
                    aw.connectors,
                    board,
                    lambda: ["Task", "WebSearch", "WebFetch"],
                    agent_scope,
                    lambda: self.live_config.current().permissions,
                    DataReach(self.data_registry, self.permissions),
                ),
                SkillRoutes(
                    self.skills,
                    aw.agents,
                    AgentEditScope(
                        aw.agents,
                        aw.connectors,
                        w.groups,
                        PermissionAudience(w.authorizer),
                        self.permissions,
                        self.data_registry,
                    ),
                ),
                HistoryRoutes(
                    self.repo_world.store,
                    self.repo_world.collections,
                    SecretExtractor(self.variables, self.variable_resolver),
                ),
                VariableRoutes(
                    self.variables,
                    self.variable_resolver,
                    aw.connectors,
                    SettingsVariables(self.channel_catalog, []),
                ),
                ConnectorAuthRoutes(authorizer, aw.connectors, None, self.audience),
                ConnectorRoutes(
                    aw.connector_store,
                    aw.connectors,
                    board,
                    aw.agents,
                    self.audience,
                    authorizer=authorizer,
                    tokens=self.tokens,
                    resolver=self.variable_resolver,
                    probe=self.probe,
                    secrets=SecretExtractor(self.variables, self.variable_resolver),
                    code=CodeConnectors(
                        CodeConnectorLibrary([EXAMPLES]),
                        self.tmp_path / "connector-state",
                        lambda: "UTC",
                        self.variable_resolver,
                    ),
                    variables=self.variables,
                    groups=w.groups,
                ),
                SettingsRoutes(
                    AiosYamlFile(self.config_file, live=self.live_config),
                    self.live_config,
                    w.users,
                    w.groups,
                    w.ids,
                    self.restart,
                    self.sessions,
                    w.teams,
                    tokens=self.api_tokens,
                    team_guard=TeamGuard(w.users, w.authorizer),
                ),
                SettingsSectionRoutes(
                    AiosYamlFile(self.config_file, live=self.live_config), self.collection_overrides
                ),
                ApiDocsRoutes(self.live_config.current, OpenApiBuilder()),
                ShellRoutes(
                    self.live_config.current, ShellLauncher(self.tmp_path), self.shell_trail
                ),
                EmojiPreviewRoutes(self.live_config.current),
                VoiceSettingsRoutes(
                    self.variables,
                    self.variable_resolver,
                    self.voice_settings,
                    self.voice_transcriber,
                    self.voice_models,
                    self.local_transcriber,
                ),
                SpeechSettingsRoutes(
                    self.variables,
                    self.variable_resolver,
                    self.speech_settings,
                    self.speech_synthesizer,
                ),
                ImageSettingsRoutes(
                    self.variables,
                    self.variable_resolver,
                    self.image_settings,
                    self.image_generator,
                    self.image_models,
                    self.local_images,
                ),
                WebAuthSettingsRoutes(
                    AiosYamlFile(self.config_file), self.identities, maker, self.group_values_seen
                ),
                FilesSettingsRoutes(
                    AiosYamlFile(self.config_file),
                    FileRootGuard([self.tmp_path / "data"]),
                    self.mountinfo,
                ),
                ChannelSettingsRoutes(
                    AiosYamlFile(self.config_file),
                    self.channel_catalog,
                    ChannelValues(self.variable_resolver),
                    self.variables,
                    ["web"],
                ),
                ClaudeSettingsRoutes(
                    AiosYamlFile(self.config_file, live=self.live_config),
                    self.variables,
                    self.variable_resolver,
                    lambda: self.live_config.current().agent.auth,
                    self.sign_in_check,
                ),
                WebhookRoutes(
                    self.webhooks,
                    WebhookPoster(WebhookTemplate(self.variable_resolver), enabled=True),
                    SecretExtractor(self.variables, self.variable_resolver),
                ),
                MemoryRoutes(
                    self.memories,
                    w.users,
                    w.ids,
                    w.clock,
                    MemoryPromptSection(self.memories, w.teams),
                    w.teams,
                ),
                self.voice,
                ApprovalRoutes(
                    w.approvals,
                    w.approval_service,
                    self.approval_files,
                    ApprovalJson(w.users, w.judge, w.teams),
                ),
                AllowRuleRoutes(w.allow_rules, w.allow_rule_writer, w.users, w.teams),
                ActivationRoutes(
                    w.right_activations,
                    w.activations,
                    w.authorizer,
                    ActivationNotifier(w.users, w.authorizer, ThreadOpener(w.channels)),
                    w.clock,
                    w.ids,
                ),
                StoreRoutes(
                    self.store_sources,
                    self.store_installer,
                    AiosYamlFile(self.config_file, live=self.live_config),
                    self.variable_resolver,
                    self.store_updater,
                    self.store_watch,
                ),
                AiosUpdateRoutes(self.aios_watch),
                CleanupRoutes(self.cleanup_job),
                MemoryConsolidationRoutes(
                    self.memory_passes,
                    w.users,
                    self.consolidation_applier,
                    ConsolidationApprovers(w.authorizer, self.memories),
                    self.consolidation_job,
                    ConsolidationPreview(self.memories, self.memory_versions),
                ),
                MemoryAutoApplyRoutes(w.users),
                TriggerRoutes(
                    self.triggers,
                    TriggerTiming(),
                    self.trigger_runner,
                    w.clock,
                    w.users,
                    aw.agents,
                    self.audience,
                    self.trigger_tokens,
                    self.workflows,
                    ThreadOpener(channels),
                    self.trigger_runs,
                    self.knowledge.storages.storages,
                    w.authorizer,
                ),
                WorkflowRoutes(
                    self.workflows,
                    self.workflow_runs,
                    self.workflow_runner,
                    WorkflowChecker(aw.agents, self.webhooks, self.workflows, templates),
                    w.users,
                    aw.agents,
                    self.webhooks,
                    SenderDirectory({"signal": lambda: self.signal}, ["signal"]),
                    self.audience,
                    w.groups,
                    self.workflow_samples,
                    self.workflow_tester,
                    w.clock,
                ),
                TriggerHookRoutes(
                    self.triggers,
                    self.trigger_tokens,
                    TriggerRunner(w.users, ThreadOpener(channels), gateway, runs=self.trigger_runs),
                    w.clock,
                    lambda: self.triggers_config,
                ),
                BudgetRoutes(
                    BudgetPolicy(
                        lambda: self.live_config.current().budgets,
                        self.budget_ledger,
                        self.budget_extension_service,
                        budget_calendar,
                    ),
                    self.budget_ledger,
                    self.budget_extension_service,
                    w.users,
                    w.groups,
                    lambda: self.live_config.current().budgets,
                    lambda: True,
                ),
                UsageRoutes(
                    UsageStatistics(
                        self.usage,
                        w.users,
                        w.conversations,
                        self.triggers,
                        self.memories,
                        lambda: "Europe/Zurich",
                    ),
                    self.usage,
                    self.usage_trail,
                    w.clock,
                ),
            ],
            self.restart,
            port=0,
            static_dir=self._built_page(),
            limiter=RateLimiter(
                lambda: self.rate_limits,  # type: ignore[arg-type, return-value]
                ClientAddress(["127.0.0.0/8"]),
                GroupLimits(w.groups),
                now=lambda: self.now,
            )
            if self.rate_limits
            else None,
        )
        # The limits as in WebServer.run; TestServer drops what its constructor gets.
        test_server = TestServer(server.build())
        await test_server.start_server(**HEADER_LIMITS)
        self.client = TestClient(test_server)
        await self.client.start_server()
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.client.close()
        self._channel_task.cancel()
        self._embed_task.cancel()

    def _built_page(self) -> Path:
        static = self.tmp_path / "static"
        (static / "assets").mkdir(parents=True)
        (static / "index.html").write_text('<script src="/static/assets/index-abc123.js"></script>')
        (static / "embed.html").write_text('<script src="/static/assets/embed-abc123.js"></script>')
        (static / "assets" / "index-abc123.js").write_text("console.log('ai-os')")
        return static

    def headers(self, email: str | None, write: bool = False) -> dict[str, str]:
        headers = {"X-Test-Email": email} if email else {}
        if write:
            headers["X-Aios"] = "1"
        return headers
