from typing import Any

from aiohttp import web

from aios.approvals.allow_rule_writer import AllowRuleWriter
from aios.approvals.allow_rules import AllowRules
from aios.entities.approvals.allow_reach import AllowReach
from aios.entities.approvals.allow_rule import AllowRule
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class AllowRuleRoutes(WebRoutes):
    """The standing rules ("allow from now on"): all of them under Settings →
    Permissions (administrators), an agent's on its page (who may manage agents),
    on the Approvals page those one made and those that skip one's own questions:
    for oneself, a team one is in, or everyone (anyone). Each says whose calls it
    covers, whether it applies now, and why not (expired, its author gone or no
    longer allowed to approve it).

    Its author, the person it covers, a member of the team it covers, or an
    administrator removes one: one commit,
    authored by them, and an entry in the audit trail. Rules are made only by
    answering an approval (`ApprovalRoutes`), never here."""

    def __init__(
        self,
        rules: AllowRules,
        writer: AllowRuleWriter,
        users: Collection[User],
        teams: Collection[Team] | None = None,
    ) -> None:
        self._rules = rules
        self._writer = writer
        self._users = users
        self._teams = teams

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/allow-rules", self._list)
        app.router.add_delete("/api/allow-rules/{id}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        agent = request.query.get("agent")
        if request.query.get("mine"):
            caller = WebAuth.caller(request)
            shown = [
                r
                for r in self._rules.all()
                if caller.user.id in (r.author_id, r.owner_id)
                or r.covers(caller.user.id, caller.user.team_ids)
            ]
        elif agent is not None:
            caller = WebAuth.caller_any(request, Permission.ADMINISTER, Permission.MANAGE_AGENTS)
            shown = [r for r in self._rules.all() if r.agent == agent]
        else:
            caller = WebAuth.caller(request, Permission.ADMINISTER)
            shown = self._rules.all()
        shown.sort(key=lambda r: r.created_at, reverse=True)
        return web.json_response({"rules": [self._json(r, caller) for r in shown]})

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        rule = next((r for r in self._rules.all() if r.id == request.match_info["id"]), None)
        if rule is None:
            raise web.HTTPNotFound(text="no such rule")
        if not self._may_remove(rule, caller):
            raise web.HTTPForbidden(
                text="only its author, whom it covers (a team's members, not everyone) or an "
                "administrator removes a rule"
            )
        await self._writer.remove(rule, caller.user)
        return web.json_response({"ok": True})

    @staticmethod
    def _may_remove(rule: AllowRule, caller: WebCaller) -> bool:
        """Its author, the person it covers, a member of the team it covers (removing
        it only asks again), or an administrator. A rule for everyone is not for
        everyone to remove."""
        if caller.user.id in (rule.author_id, rule.owner_id) or caller.can(Permission.ADMINISTER):
            return True
        return rule.reach is AllowReach.TEAM and rule.team_id in caller.user.team_ids

    def _json(self, rule: AllowRule, caller: WebCaller) -> dict[str, Any]:
        owner = self._users.get(rule.owner_id) if rule.owner_id else None
        team = self._teams.get(rule.team_id) if self._teams is not None and rule.team_id else None
        return {
            # Digests only, and only the names for whoever did not make it or is not
            # covered by it alone: a rule shows nobody else's call.
            **rule.model_dump(mode="json"),
            "arguments": rule.arguments
            if caller.user.id in (rule.author_id, rule.owner_id)
            or caller.can(Permission.ADMINISTER)
            else dict.fromkeys(rule.arguments, ""),
            "description": self._writer.describe(rule),
            "owner_name": owner.name if owner else rule.owner_name,
            "team_name": team.name if team else rule.team_id,
            "inactive": self._rules.why_not(rule),
            "removable": self._may_remove(rule, caller),
        }
