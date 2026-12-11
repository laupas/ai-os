from typing import Any

import yaml

from aios.entities.workflows.workflow import Workflow


class WorkflowYaml:
    """A workflow as the YAML text the console's YAML tab shows: the file in the
    configuration repository, without its name."""

    @staticmethod
    def dump(workflow: Workflow) -> str:
        data = {k: v for k, v in workflow.model_dump(mode="json").items() if k != "id"}
        return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=1000)

    @staticmethod
    def load(text: str, workflow_id: str) -> dict[str, Any]:
        try:
            data = yaml.safe_load(text)
        except yaml.YAMLError as exc:
            raise ValueError(f"not YAML: {exc}") from exc
        if data is None:
            data = {}
        if not isinstance(data, dict):
            raise ValueError("the YAML must be a mapping")
        return {**data, "id": workflow_id}
