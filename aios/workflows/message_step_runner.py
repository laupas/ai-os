from typing import Any

from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.tools.send_message_tool import SendMessageTool
from aios.workflows.run_session import RunSession
from aios.workflows.step_runner import StepRunner
from aios.workflows.workflow_templates import WorkflowTemplates
from aios.workflows.workflow_tool_caller import WorkflowToolCaller


class MessageStepRunner(StepRunner):
    """Sends a message through `send_message`: a recipient without
    `receive_unapproved` is asked for, as when an agent sends it."""

    def __init__(
        self, tool: SendMessageTool, caller: WorkflowToolCaller, templates: WorkflowTemplates
    ) -> None:
        self._tool = tool
        self._caller = caller
        self._templates = templates

    @property
    def kind(self) -> StepKind:
        return StepKind.SEND_MESSAGE

    async def run(
        self, step: WorkflowStep, scope: dict[str, Any], session: RunSession, key: str
    ) -> Any:
        assert step.send_message is not None
        spec = step.send_message
        args: dict[str, Any] = {
            "recipient": self._templates.render(spec.to, scope),
            "text": self._templates.render(spec.text, scope),
        }
        if spec.via:
            args["via"] = spec.via
        if spec.subject:
            args["subject"] = self._templates.render(spec.subject, scope)
        await session.update_step(key, input=args)
        return await self._caller.call(self._tool, args, session, key)
