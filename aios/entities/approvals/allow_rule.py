from datetime import datetime
from typing import Any

from pydantic import BaseModel

from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.argument_digest import ArgumentDigest
from aios.entities.users.permission import Permission


class AllowRule(BaseModel):
    """ "Allow from now on": a question its author answered Yes to, no longer asked
    for calls like it. Kept in the configuration repository (`approval-rules/`), one
    commit per change, authored by whoever made or removed it.

    It never allows anything by itself: it only skips a question its author could
    answer, for the people its `reach` names, judged again on every call
    (`AllowRules`), so it reaches no further than its author does at that moment and
    stops when they lose the right."""

    id: str
    scope: AllowScope
    tool_name: str
    agent: str | None = None
    """The calling agent it is for; None: direct calls (MCP clients, workflow steps)."""
    arguments: dict[str, Any] = {}
    """`exact`: the whole input's digest under `*`; `pattern`: each chosen argument's
    digest (`ArgumentDigest`: never a value, the repository keeps its history);
    `tool`: empty."""
    approver_permission: Permission = Permission.APPROVE
    """The right that answered the question it came from (shown; the check is live)."""
    author_id: str
    author_name: str = ""
    reach: AllowReach = AllowReach.PERSON
    """Whose calls it covers: one person's (`owner_id`), one team's (`team_id`), or
    everyone's."""
    owner_id: str | None = None
    owner_name: str = ""
    team_id: str | None = None
    from_approval: str | None = None
    created_at: datetime
    expires_at: datetime | None = None

    def expired(self, now: datetime) -> bool:
        return self.expires_at is not None and now >= self.expires_at

    def covers(self, user_id: str, team_ids: list[str]) -> bool:
        """Whether a call made for this person is within its reach."""
        if self.reach is AllowReach.PERSON:
            return self.owner_id == user_id
        if self.reach is AllowReach.TEAM:
            return self.team_id is not None and self.team_id in team_ids
        return True

    def matches(self, tool_name: str, tool_input: dict[str, Any], agent: str | None) -> bool:
        if tool_name != self.tool_name or agent != self.agent:
            return False
        if self.scope is AllowScope.EXACT:
            if ArgumentDigest.WHOLE in self.arguments and len(self.arguments) == 1:
                return ArgumentDigest.same(self.arguments[ArgumentDigest.WHOLE], tool_input)
            return tool_input == self.arguments
        if self.scope is AllowScope.PATTERN:
            return bool(self.arguments) and all(
                key in tool_input and ArgumentDigest.same(value, tool_input[key])
                for key, value in self.arguments.items()
            )
        return True
