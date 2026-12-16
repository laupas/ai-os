from collections.abc import Callable
from typing import Any

from aiohttp import web
from pydantic import ValidationError

from aios.budgets.budget_extension_request import BudgetExtensionRequest
from aios.budgets.budget_extensions import BudgetExtensions
from aios.budgets.budget_ledger import BudgetLedger
from aios.budgets.budget_policy import BudgetPolicy
from aios.budgets.budget_status import BudgetStatus
from aios.config.budgets_config import BudgetsConfig
from aios.entities.budgets.budget_scope import BudgetScope
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class BudgetRoutes(WebRoutes):
    """The budgets as they stand: spent, held and allowed per period. Everyone sees
    the budgets that apply to them (their own and their groups'); administrators see
    every budget, and grant or revoke one-off extensions, which the audit trail
    records (`budget-extensions`). The limits themselves are aios.yaml's
    `budgets`, saved like any settings section."""

    def __init__(
        self,
        policy: BudgetPolicy,
        ledger: BudgetLedger,
        extensions: BudgetExtensions,
        users: Collection[User],
        groups: Collection[Group],
        config: Callable[[], BudgetsConfig],
        estimated: Callable[[], bool],
    ) -> None:
        self._policy = policy
        self._ledger = ledger
        self._extensions = extensions
        self._users = users
        self._groups = groups
        self._config = config
        self._estimated = estimated

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/budgets", self._list)
        app.router.add_post("/api/budgets/extensions", self._grant)
        app.router.add_delete("/api/budgets/extensions/{id}", self._revoke)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.CHAT)
        await self._ledger.ready()
        everyone = caller.can(Permission.ADMINISTER)
        statuses = (
            self._policy.all(self._users.all()) if everyone else self._policy.statuses(caller.user)
        )
        body: dict[str, Any] = {
            "estimated": self._estimated(),
            "warn_at": self._config().warn_at,
            "everyone": everyone,
            "budgets": [self._status(s) for s in statuses],
        }
        if everyone:
            body["extensions"] = [
                {
                    **e.model_dump(mode="json"),
                    **self._names(e.scope, e.target, e.user_id),
                    "granted_by_name": self._user_name(e.granted_by),
                }
                for e in self._extensions.current()
            ]
        return web.json_response(body)

    async def _grant(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.ADMINISTER)
        try:
            asked = BudgetExtensionRequest.model_validate(await request.json())
        except (ValidationError, ValueError) as exc:
            raise web.HTTPBadRequest(text=f"not an extension: {exc}") from exc
        if not self._configured(asked):
            raise web.HTTPBadRequest(
                text=f"no {asked.period} budget is set for {asked.scope} {asked.target}"
            )
        extension = await self._extensions.grant(
            asked.scope,
            asked.target,
            asked.period,
            asked.amount_usd,
            asked.reason.strip(),
            caller.user.id,
            asked.user_id,
        )
        return web.json_response(extension.model_dump(mode="json"), status=201)

    async def _revoke(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        revoked = await self._extensions.revoke(request.match_info["id"])
        if revoked is None:
            raise web.HTTPNotFound(text="no such extension")
        return web.json_response({"revoked": revoked.id})

    def _configured(self, asked: BudgetExtensionRequest) -> bool:
        config = self._config()
        limits = {
            BudgetScope.USER: config.users,
            BudgetScope.GROUP: config.groups,
            BudgetScope.AGENT: config.agents,
            BudgetScope.TRIGGER: config.triggers,
        }[asked.scope]
        limit = limits.get(asked.target)
        if limit is None or getattr(limit, asked.period.value) is None:
            return False
        per_member = getattr(limit, "per_member", False)
        return (asked.user_id is not None) == per_member

    def _status(self, status: BudgetStatus) -> dict[str, Any]:
        return {
            **status.model_dump(mode="json"),
            **self._names(status.scope, status.target, status.user_id),
            "label": status.label(),
        }

    def _names(self, scope: BudgetScope, target: str, user_id: str | None) -> dict[str, str]:
        """The names people know a user or group by; an agent's and a trigger's name
        is already its id. A budget for someone since deleted keeps the id."""
        return {"target_name": self._name(scope, target), "user_name": self._user_name(user_id)}

    def _name(self, scope: BudgetScope, target: str) -> str:
        if scope is BudgetScope.USER:
            return self._user_name(target)
        if scope is BudgetScope.GROUP:
            group = self._groups.get(target)
            return group.name if group else target
        return target

    def _user_name(self, user_id: str | None) -> str:
        if user_id is None:
            return ""
        user = self._users.get(user_id)
        return user.name if user else user_id
