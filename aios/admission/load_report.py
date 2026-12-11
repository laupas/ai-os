from pydantic import BaseModel

from aios.admission.admission_snapshot import AdmissionSnapshot
from aios.admission.container_resources import ContainerResources
from aios.admission.runner_load import RunnerLoad


class LoadReport(BaseModel):
    """What runs right now, here and on the runners."""

    turns: AdmissionSnapshot
    runners: list[RunnerLoad]
    runner_waiting: int = 0
    """Turns waiting for a runner, every fitting one being busy."""
    resources: ContainerResources
