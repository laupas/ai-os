from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.goals.goal_owner_decision import GoalOwnerDecision
from aios.goals.goal_owner_verdict import GoalOwnerVerdict
from aios.storage.collection import Collection
from aios.tools.found_recipients import FoundRecipients
from aios.tools.message_recipients import MessageRecipients
from aios.users.authorizer import Authorizer

SELF = ("", "me", "myself")
USER_PREFIX = "user:"


class GoalOwnerCheck:
    """Whom a new goal may belong to: the same rights as messaging them, since a
    goal for someone reaches them (its follow-ups, its overdue notice).

    The owner is named as a `send_message` recipient is (`MessageRecipients`: a user
    by name or alias, a team by `team:<id>` or its name), or as `user:<id>`, which
    the console sends. A goal for oneself or for a
    team one is in is free; one for anyone else is free only when every person it
    reaches has `trusted_recipient`, and otherwise needs an approver's yes, exactly
    as a message to them would.
    """

    def __init__(
        self,
        recipients: MessageRecipients,
        authorizer: Authorizer,
        users: Collection[User] | None = None,
    ) -> None:
        self._recipients = recipients
        self._authorizer = authorizer
        self._users = users

    def decide(self, user: User, owner: str | None) -> GoalOwnerDecision:
        named = (owner or "").strip()
        if named.casefold() in SELF:
            return GoalOwnerDecision(
                verdict=GoalOwnerVerdict.FREE, owner_user_id=user.id, label=user.name
            )
        found = self._find(named)
        if found is None:
            return GoalOwnerDecision(
                verdict=GoalOwnerVerdict.REFUSED, reason=f"No user or team called {named!r}."
            )
        if found.team:
            own = found.team_id in user.team_ids
            decision = GoalOwnerDecision(
                verdict=GoalOwnerVerdict.FREE, owner_team_id=found.team_id, label=found.label
            )
        else:
            [person] = found.users
            own = person.id == user.id
            decision = GoalOwnerDecision(
                verdict=GoalOwnerVerdict.FREE, owner_user_id=person.id, label=found.label
            )
        trusted = all(
            self._authorizer.has(u, Permission.TRUSTED_RECIPIENT)
            for u in found.users
            if u.id != user.id
        )
        if own or trusted:
            return decision
        return decision.model_copy(update={"verdict": GoalOwnerVerdict.ASK})

    def _find(self, named: str) -> FoundRecipients | None:
        if named.casefold().startswith(USER_PREFIX):
            user = self._users.get(named[len(USER_PREFIX) :]) if self._users else None
            return FoundRecipients(label=user.name, users=[user], team=False) if user else None
        return self._recipients.find(named)
