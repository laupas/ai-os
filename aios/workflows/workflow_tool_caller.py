from typing import Any

from aios.approvals.approval_policy import ApprovalPolicy
from aios.approvals.approval_service import ApprovalService
from aios.approvals.policy_verdict import PolicyVerdict
from aios.approvals.tool_call import ToolCall
from aios.tools.aios_tool import AiosTool
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.workflows.run_conversation import RunConversation
from aios.workflows.run_declined_error import RunDeclinedError
from aios.workflows.run_session import RunSession
from aios.workflows.step_failed_error import StepFailedError

YES, NO = "Yes", "No"


class WorkflowToolCaller:
    """Runs an ai-os tool for a step, as an agent's call would run: the same
    rules decide first (`policy`: tools switched off, the rules ai-os keeps for
    messages and webhooks, tools set to `ask`), and a question is put to a person
    in the run's conversation. A No ends the run."""

    def __init__(
        self, policy: ApprovalPolicy, approvals: ApprovalService, conversation: RunConversation
    ) -> None:
        self._policy = policy
        self._approvals = approvals
        self._conversation = conversation

    async def call(
        self, tool: AiosTool, args: dict[str, Any], session: RunSession, key: str
    ) -> str:
        conversation_id, binding = await self._conversation.open(session)
        decision = self._policy.evaluate(
            ToolCall(
                tool_name=AiosToolServer.TOOL_PREFIX + tool.name,
                tool_input=args,
                user=session.user,
                conversation_id=conversation_id,
                agent=None,
            )
        )
        if decision.verdict is PolicyVerdict.DENY:
            raise StepFailedError(decision.reason)
        if decision.verdict is PolicyVerdict.ASK:
            conversation_id, binding = await self._conversation.reach(session)
            await session.waiting(key)
            answer = await self._approvals.request(
                conversation_id,
                binding,
                f"Workflow {session.run.workflow}: {decision.question}",
                [YES, NO],
                decision.approver_permission,
                preview=decision.preview.model_copy(
                    update={"title": f"Workflow {session.run.workflow}: {decision.preview.title}"}
                )
                if decision.preview
                else None,
                change=decision.change,
                call=decision.call,
                requester_id=session.user.id,
            )
            await session.resumed(key)
            if answer is None:
                raise StepFailedError("Nobody approved in time, so it was not done.")
            if answer != YES:
                raise RunDeclinedError(f"{tool.name} was declined")
        try:
            return await tool.run(
                args,
                ToolContext(conversation_id=conversation_id, user=session.user, binding=binding),
            )
        except ToolError as exc:
            raise StepFailedError(str(exc)) from exc
