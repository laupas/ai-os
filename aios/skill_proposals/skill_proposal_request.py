from pydantic import BaseModel, ConfigDict, Field


class SkillProposalRequest(BaseModel):
    """What an agent proposes (`propose_skill`)."""

    model_config = ConfigDict(extra="forbid")

    name: str
    description: str
    content: str
    agents: list[str] = Field(min_length=1)
    reason: str = ""
