import re
from enum import StrEnum

from aios.entities.knowledge.knowledge_collection import KnowledgeCollection
from aios.entities.storages.storage import Storage
from aios.entities.triggers.trigger import Trigger
from aios.entities.users.permission import Permission


class RenameKind(StrEnum):
    """What can be renamed: things whose name is their id, which others refer to."""

    AGENT = "agent"
    SKILL = "skill"
    CONNECTOR = "connector"
    WEBHOOK = "webhook"
    WORKFLOW = "workflow"
    TRIGGER = "trigger"
    KNOWLEDGE = "knowledge"
    STORAGE = "storage"

    @property
    def permission(self) -> Permission:
        """The right that edits it, and so renames it."""
        return {
            RenameKind.AGENT: Permission.MANAGE_AGENTS,
            RenameKind.SKILL: Permission.MANAGE_SKILLS,
            RenameKind.CONNECTOR: Permission.MANAGE_CONNECTORS,
            RenameKind.WEBHOOK: Permission.ADMINISTER,
            RenameKind.WORKFLOW: Permission.MANAGE_WORKFLOWS,
            RenameKind.TRIGGER: Permission.MANAGE_TRIGGERS,
            RenameKind.KNOWLEDGE: Permission.ADMINISTER,
            RenameKind.STORAGE: Permission.ADMINISTER,
        }[self]

    @property
    def pattern(self) -> re.Pattern[str]:
        """What a name of it may be, as where it is made."""
        return {
            RenameKind.AGENT: re.compile(r"^[a-z][a-z0-9-]{0,40}$"),
            RenameKind.SKILL: re.compile(r"^[a-z][a-z0-9-]{0,40}$"),
            RenameKind.CONNECTOR: re.compile(r"^[a-z][a-z0-9_-]{0,40}$"),
            RenameKind.WEBHOOK: re.compile(r"^[a-z][a-z0-9-]*$"),
            RenameKind.WORKFLOW: re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$"),
            RenameKind.TRIGGER: Trigger.NAME,
            RenameKind.KNOWLEDGE: KnowledgeCollection.NAME,
            RenameKind.STORAGE: Storage.NAME,
        }[self]

    @property
    def collection(self) -> str:
        return {
            RenameKind.AGENT: "agents",
            RenameKind.SKILL: "skills",
            RenameKind.CONNECTOR: "connectors",
            RenameKind.WEBHOOK: "webhooks",
            RenameKind.WORKFLOW: "workflows",
            RenameKind.TRIGGER: "triggers",
            RenameKind.KNOWLEDGE: "knowledge",
            RenameKind.STORAGE: "storages",
        }[self]
