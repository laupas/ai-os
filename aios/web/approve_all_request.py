from pydantic import BaseModel, Field


class ApproveAllRequest(BaseModel):
    """The console's "approve all": the approvals the caller saw together."""

    ids: list[str] = Field(min_length=1, max_length=100)
