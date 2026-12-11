from pydantic import BaseModel


class WorkflowIssue(BaseModel):
    """Something wrong with a workflow being edited, on the step it is about (None:
    the workflow as a whole), in words for the editor."""

    step: str | None = None
    message: str
