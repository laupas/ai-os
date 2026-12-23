from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, ConfigDict, field_validator, model_validator

from aios.config.agent_config import AgentConfig
from aios.config.ai_notice_config import AiNoticeConfig
from aios.config.aios_updates_config import AiosUpdatesConfig
from aios.config.api_docs_config import ApiDocsConfig
from aios.config.approval_config import ApprovalConfig
from aios.config.budgets_config import BudgetsConfig
from aios.config.channel_config import ChannelConfig
from aios.config.cleanup_config import CleanupConfig
from aios.config.connector_override import ConnectorOverride
from aios.config.files_config import FilesConfig
from aios.config.goals_config import GoalsConfig
from aios.config.icons_config import IconsConfig
from aios.config.knowledge_config import KnowledgeConfig
from aios.config.mail_config import MailConfig
from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.config.owner_config import OwnerConfig
from aios.config.python_config import PythonConfig
from aios.config.rate_limit_config import RateLimitConfig
from aios.config.shell_config import ShellConfig
from aios.config.skill_proposals_config import SkillProposalsConfig
from aios.config.storages_config import StoragesConfig
from aios.config.store_config import StoreConfig
from aios.config.store_updates_config import StoreUpdatesConfig
from aios.config.triggers_config import TriggersConfig
from aios.config.web_config import WebConfig
from aios.config.workflows_config import WorkflowsConfig
from aios.entities.agents.data_access import DataAccess
from aios.entities.agents.permission_values import PermissionValues
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.users.language import Language


class AppConfig(BaseModel):
    """Behaviour, from config.yaml on the data volume."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    channels: dict[str, ChannelConfig] = {"web": ChannelConfig()}
    """The channels ai-os uses, by name: `slack`, `teams`, `web`, `embed`, `signal`,
    `mail`, `webhook`, `telegram`. What each can do (chat, send) is its own; its tokens and
    numbers are Variables."""
    timezone: str = "Europe/Zurich"
    """For triggers and dates in prompts: an IANA name such as `Europe/Zurich`."""
    language: Language = Language.EN
    """The language of the console, and the one ai-os writes in, for everyone who has
    not chosen their own: `en`, `de`, `fr`, `it` or `pl`."""
    owner: OwnerConfig | None = None
    approval: ApprovalConfig = ApprovalConfig()
    agent: AgentConfig = AgentConfig()
    triggers: TriggersConfig = TriggersConfig()
    mail: MailConfig = MailConfig()
    """Mail people send to ai-os: unknown senders, the authentication asked for."""
    workflows: WorkflowsConfig = WorkflowsConfig()
    skill_proposals: SkillProposalsConfig = SkillProposalsConfig()
    """Skills agents propose after a task: how many may wait for an administrator."""
    files: FilesConfig = FilesConfig()
    web: WebConfig = WebConfig()
    store: StoreConfig = StoreConfig()
    store_updates: StoreUpdatesConfig = StoreUpdatesConfig()
    aios_updates: AiosUpdatesConfig = AiosUpdatesConfig()
    cleanup: CleanupConfig = CleanupConfig()
    goals: GoalsConfig = GoalsConfig()
    """Goals ai-os follows across days: how often a waiting one is checked again."""
    memory_consolidation: MemoryConsolidationConfig = MemoryConsolidationConfig()
    knowledge: KnowledgeConfig = KnowledgeConfig()
    """Knowledge collections: when changed files are indexed, and the largest file."""
    storages: StoragesConfig = StoragesConfig()
    """Storages, the folders people and agents keep files in: the largest file, and
    how many earlier versions are kept."""
    api_docs: ApiDocsConfig = ApiDocsConfig()
    shell: ShellConfig = ShellConfig()
    python: PythonConfig = PythonConfig()
    rate_limits: RateLimitConfig = RateLimitConfig()
    icons: IconsConfig = IconsConfig()
    ai_notice: AiNoticeConfig = AiNoticeConfig()
    """How people are told a text came from an AI; applies without a restart."""
    budgets: BudgetsConfig = BudgetsConfig()
    """Spending limits per user, group, agent and trigger; applies without a restart."""
    connectors: dict[str, ConnectorOverride] = {}
    """The older place for a code connector's fixed settings, by its name. Moved
    onto the connector at the next start and taken out of here; a manifest's
    `x-locked` keeps a setting from agents now."""
    mcp_servers: dict[str, dict[str, Any]] = {}
    """External MCP servers, in Claude Code's `.mcp.json` shape. Copied into the
    connectors on the first start and not read again; manage them in the console."""
    permissions: dict[str, ToolApproval | DataAccess] = {}
    """What agents may do, whichever agent it is, unless an agent's own
    `permissions` say otherwise: a tool (`mcp__<connector>__*` for all of a
    connector's) to `ask`, `allow` or `deny`, and `data:<collection>` to `none`,
    `read`, `ask` or `write`. `deny` and `none` here are final; an agent cannot
    override them. A tool left out runs without asking, unless a code connector's
    manifest asks for it; a collection left out is `none`. Formerly `approval.tools`
    (`always`, `deny`) and `collection_access`, which are still read."""

    @field_validator("permissions", mode="before")
    @classmethod
    def _parse_permissions(cls, value: Any) -> dict[str, ToolApproval | DataAccess]:
        return PermissionValues.parse(value)

    @field_validator("timezone")
    @classmethod
    def _known_timezone(cls, name: str) -> str:
        try:
            ZoneInfo(name)
        except (ZoneInfoNotFoundError, ValueError) as exc:
            raise ValueError(f"unknown timezone {name!r}; e.g. Europe/Zurich") from exc
        return name

    @model_validator(mode="before")
    @classmethod
    def _read_older_files(cls, data: Any) -> Any:
        if isinstance(data, dict):
            data = cls._channels_as_one_map(data)
            data = cls._schedules_as_triggers(data)
            data = cls._older_permissions(data)
        # Until 2026-11-06 trading was part of ai-os, with its limits as `trading:`
        # here. Refused rather than ignored: ignoring it would drop the limits.
        if isinstance(data, dict) and "trading" in data:
            raise ValueError(
                "trading: is not read any more; trading is a code connector now, and its "
                "limits go under connectors.<its name>.settings"
            )
        return data

    @staticmethod
    def _channels_as_one_map(data: dict[str, Any]) -> dict[str, Any]:
        """Until 2026-11-19, `channels: [slack, web]` and `senders: [signal]` were two
        lists of names; both are still read, as one map of channels that are on.
        A channel written without anything (`slack:`) is on."""
        channels = data.get("channels", ["web"] if "senders" in data else None)
        if channels is None:
            return data
        data = dict(data)
        merged: dict[str, Any] = (
            {name: {} for name in channels}
            if isinstance(channels, list)
            else {k: {} if v is None else v for k, v in dict(channels).items()}
        )
        for name in data.pop("senders", None) or []:
            merged.setdefault(name, {})
        data["channels"] = merged
        return data

    @staticmethod
    def _schedules_as_triggers(data: dict[str, Any]) -> dict[str, Any]:
        """Until 2026-11-23 triggers were schedules: `scheduler:` and the
        `schedules` collection's access are read under their new names."""
        data = dict(data)
        if "scheduler" in data:
            data.setdefault("triggers", data.pop("scheduler"))
            data.pop("scheduler", None)
        access = data.get("collection_access")
        if isinstance(access, dict) and "schedules" in access:
            access = dict(access)
            access.setdefault("triggers", access.pop("schedules"))
            access.pop("schedules", None)
            data["collection_access"] = access
        return data

    @staticmethod
    def _older_permissions(data: dict[str, Any]) -> dict[str, Any]:
        """Until 2026-12-08 tools were set under `approval` (`tools`, and before that
        `always` and `deny`) and collections under `collection_access`. Read into
        `permissions`; what `permissions` itself says wins."""
        approval = data.get("approval")
        older: dict[str, Any] = {}
        if isinstance(approval, dict) and {"tools", "always", "deny"} & approval.keys():
            approval = dict(approval)
            older |= {name: "ask" for name in approval.pop("always", None) or []}
            older |= {name: "deny" for name in approval.pop("deny", None) or []}
            older |= approval.pop("tools", None) or {}
            data = {**data, "approval": approval}
        access = data.get("collection_access")
        if "collection_access" in data:
            data = {k: v for k, v in data.items() if k != "collection_access"}
            if isinstance(access, dict):
                older |= {PermissionValues.data_key(str(k)): v for k, v in access.items()}
        if older:
            data["permissions"] = {**older, **(data.get("permissions") or {})}
        return data

    def enabled_channels(self) -> list[str]:
        return [name for name, channel in self.channels.items() if channel.enabled]
