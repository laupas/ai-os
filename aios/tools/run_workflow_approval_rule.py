import json

from aios.approvals.approval_rule import ApprovalRule
from aios.approvals.policy_decision import PolicyDecision
from aios.approvals.tool_call import ToolCall
from aios.entities.agents.tool_approval import ToolApproval
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.tools.aios_tool_server import AiosToolServer
from aios.tools.run_workflow_tool import RunWorkflowTool
from aios.users.audience import Audience
from aios.workflows.run_factory import RunFactory


class RunWorkflowApprovalRule(ApprovalRule):
    """Each workflow says whether an agent's start is asked for, allowed or refused
    (`approval`). One that is off, not for the user, or given inputs that do not
    fit is refused before anyone is asked."""

    TOOL = AiosToolServer.TOOL_PREFIX + RunWorkflowTool.NAME

    def __init__(self, workflows: Collection[Workflow], audience: Audience) -> None:
        self._workflows = workflows
        self._audience = audience

    def evaluate(self, call: ToolCall) -> PolicyDecision | None:
        if call.tool_name != self.TOOL:
            return None
        name = str(call.tool_input.get("workflow", ""))
        workflow = self._workflows.get(name)
        if workflow is None or not workflow.enabled:
            return PolicyDecision.deny(f"No workflow called {name!r} is on.")
        if not self._audience.includes(call.user, workflow.available_to):
            return PolicyDecision.deny(f"The workflow {name} is not available to {call.user.name}.")
        if workflow.approval is ToolApproval.DENY:
            return PolicyDecision.deny(f"Agents may not start {name}.")
        inputs = call.tool_input.get("inputs") or {}
        if not isinstance(inputs, dict):
            return PolicyDecision.deny("`inputs` must be an object.")
        problems = RunFactory.problems(workflow, inputs)
        if problems:
            return PolicyDecision.deny(f"Inputs do not fit {name}: {'; '.join(problems)}")
        if workflow.approval is ToolApproval.ALLOW:
            return PolicyDecision.allow()
        about = f" ({workflow.description})" if workflow.description else ""
        shown = json.dumps(inputs, ensure_ascii=False, indent=2)
        return PolicyDecision.ask(f"Start the workflow {name}{about}?\n\n{shown}")
