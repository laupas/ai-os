from datetime import date, timedelta

from aiohttp import web

from aios.audit.audit_trail import AuditTrail
from aios.common.clock import Clock
from aios.entities.audit.audit_action import AuditAction
from aios.entities.users.permission import Permission
from aios.usage.usage_log import UsageLog
from aios.usage.usage_statistics import UsageStatistics
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

MAX_DAYS = 3 * 366


class UsageRoutes(WebRoutes):
    """Statistics: tokens, cost, turns, conversations and triggers per user.

    Everyone sees their own numbers; `view_usage` sees everyone's, and
    administrators may delete the recorded usage before a month, or all of it."""

    def __init__(
        self, statistics: UsageStatistics, usage: UsageLog, trail: AuditTrail, clock: Clock
    ) -> None:
        self._statistics = statistics
        self._usage = usage
        self._trail = trail
        self._clock = clock

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/usage", self._report)
        app.router.add_delete("/api/usage", self._delete)

    async def _report(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        start = self._date(request.query.get("from"), "from")
        end = self._date(request.query.get("to"), "to")
        if end < start or (end - start).days > MAX_DAYS:
            raise web.HTTPBadRequest(text=f"the period must run forward, at most {MAX_DAYS} days")
        everyone = caller.can(Permission.VIEW_USAGE)
        if everyone:
            only = request.query.get("user")
            user_ids = {only} if only else None
        else:
            user_ids = {caller.user.id}
        report = await self._statistics.report(start, end, user_ids)
        return web.json_response({**report.model_dump(mode="json"), "everyone": everyone})

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        before = request.query.get("before", "")
        if before == "all":
            today = self._clock.now().date()
            month = (today.replace(day=1) + timedelta(days=32)).replace(day=1)
            detail = "all"
        else:
            month = self._date(before, "before").replace(day=1)
            detail = f"before {month:%Y-%m}"
        await self._usage.delete_before(month)
        await self._trail.record("usage", "statistics", AuditAction.DELETED, detail=detail)
        return web.json_response({"deleted": detail})

    @staticmethod
    def _date(value: str | None, name: str) -> date:
        try:
            return date.fromisoformat(value or "")
        except ValueError as exc:
            raise web.HTTPBadRequest(text=f"{name} must be a date like 2026-12-01") from exc
