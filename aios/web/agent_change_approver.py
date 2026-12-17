from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approver_check import ApproverCheck
from aios.entities.agents.agent import Agent
from aios.entities.approvals.approval import Approval
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer
from aios.web.agent_edit_scope import AgentEditScope


class AgentChangeApprover(ApproverCheck):
    """Lets somebody approve the configurator saving or deleting an agent when they
    could make that very change on the Agents page themselves: `manage_agents`, and
    `AgentEditScope` allowing it to them, judged against the agent as it is when they
    answer. Approving it then gives the agent nothing its approver could not have
    given it. Skills, connectors, and every agent change beyond that scope, stay with
    administrators."""

    def __init__(self, agents: AgentCatalog, scope: AgentEditScope, authorizer: Authorizer) -> None:
        self._agents = agents
        self._scope = scope
        self._authorizer = authorizer

    def allows(self, user: User, approval: Approval) -> bool:
        change = approval.change
        if change is None or change.kind != "agents":
            return False
        actor = ActingUser(user=user, permissions=self._authorizer.permissions_of(user))
        if not actor.can(Permission.MANAGE_AGENTS):
            return False
        if change.action == "delete":
            current = self._agents.get(change.name)
            return current is not None and self._scope.may_change(actor, current) is None
        try:
            wanted = Agent.model_validate(change.document or {})
        except ValidationError:
            return False
        current = self._agents.get(wanted.id)
        if current is not None and self._scope.may_change(actor, current) is not None:
            return False
        return self._scope.refusal(actor, current, wanted) is None
