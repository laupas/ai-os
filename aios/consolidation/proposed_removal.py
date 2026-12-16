from pydantic import BaseModel, ConfigDict, Field


class ProposedRemoval(BaseModel):
    """A memory the agent proposes to drop as outdated or contradicted."""

    model_config = ConfigDict(extra="ignore")

    id: str
    reason: str | None = Field(None, max_length=500)
