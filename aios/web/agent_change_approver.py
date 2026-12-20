from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.change_approver import ChangeApprover
from aios.entities.agents.agent import Agent
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer
from aios.web.agent_edit_scope import AgentEditScope


class AgentChangeApprover(ChangeApprover):
    """Lets somebody approve the configurator saving or deleting an agent when they
    could make that very change on the Agents page themselves: `manage_agents`, and
    `AgentEditScope` allowing it to them, judged against the agent as it is when they
    answer. Approving it then gives the agent nothing its approver could not have
    given it. Every agent change beyond that scope stays with administrators."""

    kinds = ("agents",)

    def __init__(self, agents: AgentCatalog, scope: AgentEditScope, authorizer: Authorizer) -> None:
        super().__init__(authorizer)
        self._agents = agents
        self._scope = scope

    def refusal(self, actor: ActingUser, change: ApprovalChange) -> str | None:
        if not actor.can(Permission.MANAGE_AGENTS):
            return "you do not have the right to manage agents"
        if change.action == "delete":
            current = self._agents.get(change.name)
            if current is None:
                return f"there is no agent {change.name}"
            return self._scope.may_change(actor, current)
        try:
            wanted = Agent.model_validate(change.document or {})
        except ValidationError:
            return "the agent is not valid"
        current = self._agents.get(wanted.id)
        if current is not None:
            problem = self._scope.may_change(actor, current)
            if problem is not None:
                return problem
        return self._scope.refusal(actor, current, wanted)
