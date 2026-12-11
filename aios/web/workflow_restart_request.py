from pydantic import BaseModel


class WorkflowRestartRequest(BaseModel):
    from_step: str | None = None
    """A step's key: it and every step after it run again. None: the failed ones."""
