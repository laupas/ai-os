from pydantic import BaseModel, Field


class RunnerJoinRequest(BaseModel):
    """What a computer sends to become a runner."""

    token: str = Field(min_length=10, max_length=200)
    public_key: str = Field(min_length=40, max_length=60)
