from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.approver_check import ApproverCheck
from aios.entities.agents.agent import Agent
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.tools.config_change_check import ConfigChangeCheck
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer
from aios.web.agent_edit_scope import AgentEditScope


class AgentChangeApprover(ApproverCheck, ConfigChangeCheck):
    """Lets somebody approve the configurator saving or deleting an agent when they
    could make that very change on the Agents page themselves: `manage_agents`, and
    `AgentEditScope` allowing it to them, judged against the agent as it is when they
    answer. Approving it then gives the agent nothing its approver could not have
    given it. Skills, connectors, and every agent change beyond that scope, stay with
    administrators. Says why, too, so the configurator can tell whoever asked before
    the question goes to an administrator."""

    def __init__(self, agents: AgentCatalog, scope: AgentEditScope, authorizer: Authorizer) -> None:
        self._agents = agents
        self._scope = scope
        self._authorizer = authorizer

    def allows(self, user: User, approval: Approval) -> bool:
        change = approval.change
        return change is not None and self._refusal(user, change) is None

    def why_administrator(self, user: User, change: ApprovalChange) -> str | None:
        if self._authorizer.has(user, Permission.ADMINISTER):
            return None
        return self._refusal(user, change)

    def _refusal(self, user: User, change: ApprovalChange) -> str | None:
        """Why `user`, no administrator, may not approve `change`; None: they may."""
        if change.kind != "agents":
            return f"only an administrator approves changes to {change.kind}"
        actor = ActingUser(user=user, permissions=self._authorizer.permissions_of(user))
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
