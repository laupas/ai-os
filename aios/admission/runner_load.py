from pydantic import BaseModel


class RunnerLoad(BaseModel):
    """One runner in the load view."""

    id: str
    connected: bool
    active: int
    max_parallel: int
