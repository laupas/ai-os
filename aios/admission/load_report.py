from pydantic import BaseModel

from aios.admission.admission_snapshot import AdmissionSnapshot
from aios.admission.container_resources import ContainerResources
from aios.admission.runner_load import RunnerLoad


class LoadReport(BaseModel):
    """What runs right now, here and on the runners."""

    turns: AdmissionSnapshot
    runners: list[RunnerLoad]
    resources: ContainerResources
