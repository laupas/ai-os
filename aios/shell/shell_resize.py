from pydantic import BaseModel, Field


class ShellResize(BaseModel):
    """The console's terminal changed size: a text message on the shell's socket."""

    cols: int = Field(ge=2, le=1000)
    rows: int = Field(ge=1, le=500)
