from typing import Any

from aios.approvals.approval_service import ApprovalService
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.workflow_step import WorkflowStep
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_declined_error import RunDeclinedError
from aios.workflows.run_session import RunSession
from aios.workflows.step_failed_error import StepFailedError
from aios.workflows.step_runner import StepRunner
from aios.workflows.workflow_templates import WorkflowTemplates

YES, NO = "Yes", "No"


class ApproveStepRunner(StepRunner):
    """Asks the run's user in its conversation, opened on their chat channels, and
    waits. Without options it is Yes or No, and No ends the run; with options the
    answer is the output. Nobody answering in time (`approval.timeout_seconds`)
    fails the step."""

    def __init__(
        self,
        approvals: ApprovalService,
        conversation: RunConversation,
        templates: WorkflowTemplates,
    ) -> None:
        self._approvals = approvals
        self._conversation = conversation
        self._templates = templates

    @property
    def kind(self) -> StepKind:
        return StepKind.APPROVE

    async def run(
        self, step: WorkflowStep, scope: dict[str, Any], session: RunSession, key: str
    ) -> Any:
        assert step.approve is not None
        question = self._templates.render(step.approve, scope)
        options = [self._templates.render(o, scope) for o in step.options] or [YES, NO]
        await session.update_step(key, input={"question": question, "options": options})
        conversation_id, binding = await self._conversation.reach(session)
        await session.waiting(key)
        answer = await self._approvals.request(
            conversation_id,
            binding,
            question,
            options,
            voice_answerable=True,
            requester_id=session.user.id,
        )
        await session.resumed(key)
        if answer is None:
            raise StepFailedError("nobody answered in time")
        if not step.options and answer != YES:
            raise RunDeclinedError(f"{session.user.name} answered No")
        return answer
