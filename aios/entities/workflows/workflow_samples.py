from pydantic import BaseModel

from aios.entities.workflows.step_sample import StepSample


class WorkflowSamples(BaseModel):
    """Example data for editing a workflow, `id` its name: inputs to test with, and
    what each step answered. The editor offers it to pick values from and builds
    answer formats and conditions on it. Kept in the data dir: it is real data."""

    id: str
    inputs: dict = {}  # type: ignore[type-arg]
    steps: dict[str, StepSample] = {}
