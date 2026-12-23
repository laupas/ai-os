from aios.agents.agent_catalog import AgentCatalog
from aios.approvals.change_approver import ChangeApprover
from aios.entities.approvals.approval_change import ApprovalChange
from aios.entities.users.permission import Permission
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer
from aios.web.agent_edit_scope import AgentEditScope


class SkillChangeApprover(ChangeApprover):
    """Lets somebody approve the configurator saving or deleting a skill when they
    could on the Skills page: `manage_skills`, and every agent that uses the skill
    one they may edit (`AgentEditScope`; delete: may delete), as `SkillRoutes`
    asks."""

    kinds = ("skills",)

    def __init__(self, agents: AgentCatalog, scope: AgentEditScope, authorizer: Authorizer) -> None:
        super().__init__(authorizer)
        self._agents = agents
        self._scope = scope

    def refusal(self, actor: ActingUser, change: ApprovalChange) -> str | None:
        if not actor.can(Permission.MANAGE_SKILLS):
            return "you do not have the right to manage skills"
        check = self._scope.may_change if change.action == "delete" else self._scope.may_edit
        for agent in self._agents.all():
            if change.name in agent.skills:
                problem = check(actor, agent)
                if problem is not None:
                    return f"{change.name} is a skill of {agent.id}: {problem}"
        return None
