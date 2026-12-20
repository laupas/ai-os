from pydantic import BaseModel, Field

from aios.entities.knowledge.knowledge_source import KnowledgeSource
from aios.entities.users.audience_entry import AudienceEntry


class KnowledgeRequest(BaseModel):
    """A knowledge collection as the console sends it. `name` is read only when
    creating one."""

    name: str | None = None
    description: str = Field(default="", max_length=2000)
    enabled: bool = True
    available_to: list[AudienceEntry] | None = None
    agents: list[str] = []
    sources: list[KnowledgeSource] = Field(default_factory=list, max_length=10)
