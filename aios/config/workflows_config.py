from pydantic import BaseModel, ConfigDict, Field


class WorkflowsConfig(BaseModel):
    """Limits for workflow runs, in `workflows:` of aios.yaml. Read whenever a run
    starts, so a change needs no restart."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    max_steps: int = Field(500, ge=1)
    """Steps one run may take, the steps inside `if`, `foreach` and called
    workflows included. A run that needs more fails."""
    max_depth: int = Field(5, ge=1)
    """How deep a workflow may call workflows."""
    max_running: int = Field(10, ge=1)
    """Runs at the same time (not counting the ones they call). A start beyond it
    is refused."""
    max_items: int = Field(100, ge=1)
    """Items one `foreach` may go through."""
    keep_days: int = Field(90, ge=1)
    """Finished runs are deleted after this many days."""
