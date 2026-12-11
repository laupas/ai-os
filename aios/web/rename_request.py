from pydantic import BaseModel, Field


class RenameRequest(BaseModel):
    name: str = Field(min_length=1)
