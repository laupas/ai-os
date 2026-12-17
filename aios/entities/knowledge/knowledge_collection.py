import re
from typing import ClassVar

from pydantic import BaseModel, Field

from aios.entities.knowledge.knowledge_source import KnowledgeSource
from aios.entities.knowledge.storage_source import StorageSource
from aios.entities.users.audience_entry import AudienceEntry


class KnowledgeCollection(BaseModel):
    """Documents ai-os indexes so that agents can search them and cite what they
    found. `id` is its name; the file is `knowledge/<id>.yaml` in the configuration
    repository, the index is in `<data>/knowledge/<id>`. Its documents come from
    storages (`StorageSource`) or folders mounted into the container (`PathSource`).

    Only the agents named in `agents` may search it, and only for users in
    `available_to` (none: administrators only), checked on every call
    (`KnowledgeAccessApprovalRule`).
    """

    NAME: ClassVar[re.Pattern[str]] = re.compile(r"^[a-z][a-z0-9-]{0,40}$")

    id: str
    title: str
    description: str = ""
    """What is in it; agents read it to decide when to search it."""
    enabled: bool = True
    available_to: list[AudienceEntry] | None = None
    agents: list[str] = []
    """The agents granted it."""
    sources: list[KnowledgeSource] = Field(default_factory=list)

    @property
    def name(self) -> str:
        return self.id

    def storages(self) -> list[str]:
        """The storages it reads."""
        return sorted({s.storage for s in self.sources if isinstance(s, StorageSource)})
