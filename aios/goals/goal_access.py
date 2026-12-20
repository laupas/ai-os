from aios.entities.goals.goal import Goal
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.users.acting_user import ActingUser
from aios.users.authorizer import Authorizer


class GoalAccess:
    """Who may see and change which goal: the one place that decides it, for the
    console and for the goal tools alike (a tool acts as its turn's user).

    A goal is its owner's, its owner team's members' and its creator's. Beyond that
    `view_goals` sees every goal and `manage_goals` sees and changes every goal; both
    come with `administer`. The `goals` collection is `AgentAccess.NONE`, so no data
    tool goes around this.
    """

    def __init__(self, authorizer: Authorizer) -> None:
        self._authorizer = authorizer

    def acting(self, user: User) -> ActingUser:
        """`user` with their standing rights, for a turn's tool call: an agent never
        acts with a powerful right its user switched on (`Authorizer.standing_of`)."""
        return ActingUser(user=user, permissions=self._authorizer.standing_of(user))

    def sees(self, actor: ActingUser, goal: Goal) -> bool:
        return (
            self.belongs_to(actor.user, goal)
            or actor.can(Permission.VIEW_GOALS)
            or actor.can(Permission.MANAGE_GOALS)
        )

    def changes(self, actor: ActingUser, goal: Goal) -> bool:
        return self.belongs_to(actor.user, goal) or actor.can(Permission.MANAGE_GOALS)

    @staticmethod
    def belongs_to(user: User, goal: Goal) -> bool:
        """Whether it is `user`'s own: theirs, their team's, or made by them."""
        return (
            goal.owner_user_id == user.id
            or goal.created_by == user.id
            or (goal.owner_team_id is not None and goal.owner_team_id in user.team_ids)
        )
