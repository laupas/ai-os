from typing import Any

from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.tools.send_webhook_tool import SendWebhookTool
from aios.workflows.run_session import RunSession
from aios.workflows.step_runner import StepRunner
from aios.workflows.workflow_templates import WorkflowTemplates
from aios.workflows.workflow_tool_caller import WorkflowToolCaller


class WebhookStepRunner(StepRunner):
    """Posts to a webhook destination through `send_webhook`, so the destination's
    `approval` applies as for an agent. The output is what the destination said."""

    def __init__(
        self, tool: SendWebhookTool, caller: WorkflowToolCaller, templates: WorkflowTemplates
    ) -> None:
        self._tool = tool
        self._caller = caller
        self._templates = templates

    @property
    def kind(self) -> StepKind:
        return StepKind.WEBHOOK

    async def run(
        self, step: WorkflowStep, scope: dict[str, Any], session: RunSession, key: str
    ) -> Any:
        args = {"destination": step.webhook, "fields": self._templates.fill(step.fields, scope)}
        await session.update_step(key, input=args)
        return await self._caller.call(self._tool, args, session, key)
