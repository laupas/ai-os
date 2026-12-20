from datetime import timedelta
from typing import Any

from aiohttp import web

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.entities.users.right_activation import RightActivation
from aios.storage.collection import Collection
from aios.users.activation_notifier import ActivationNotifier
from aios.users.authorizer import Authorizer
from aios.users.right_activations import RightActivations
from aios.web.activation_request import ActivationRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes


class ActivationRoutes(WebRoutes):
    """Switching on one's powerful rights for a while (like Azure PIM): a member of a
    group with `administer`, `manage_people`, `manage_connectors` or `manage_sync`
    holds it only between activating it, with a reason, and the end they chose or
    ending it early. Each activation is audited (`right-activations`) and told to
    everyone else who could activate the same rights (`ActivationNotifier`).

    Holds for what the person does: the console, an approval they answer on any
    channel. Never for their agents, triggers, workflows or tokens
    (`Authorizer.standing_of`)."""

    def __init__(
        self,
        activations: Collection[RightActivation],
        current: RightActivations,
        authorizer: Authorizer,
        notifier: ActivationNotifier | None,
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._activations = activations
        self._current = current
        self._authorizer = authorizer
        self._notifier = notifier
        self._clock = clock
        self._ids = ids

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/me/activation", self._show)
        app.router.add_post("/api/me/activation", self._activate)
        app.router.add_delete("/api/me/activation", self._end)

    async def _show(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        current = self._current.current(caller.user.id)
        return web.json_response(
            {
                "activatable": sorted(self._authorizer.activatable(caller.user)),
                "activation": self._json(current) if current else None,
            }
        )

    async def _activate(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        if caller.token_id is not None:
            raise web.HTTPForbidden(text="a token never switches on a powerful right")
        body = await RequestBody.parse(request, ActivationRequest)
        missing = body.permissions - self._authorizer.activatable(caller.user)
        if missing:
            raise web.HTTPBadRequest(text=f"not yours to switch on: {', '.join(sorted(missing))}")
        now = self._clock.now()
        await self._end_running(caller.user.id)
        activation = await self._activations.put(
            RightActivation(
                id=self._ids.new_id(),
                user_id=caller.user.id,
                permissions=body.permissions,
                reason=body.reason.strip(),
                starts_at=now,
                ends_at=now + timedelta(hours=body.hours),
                created_at=now,
            )
        )
        if self._notifier is not None:
            await self._notifier.activated(caller.user, activation)
        return web.json_response({"activation": self._json(activation)})

    async def _end(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        await self._end_running(caller.user.id)
        return web.json_response({"ok": True})

    async def _end_running(self, user_id: str) -> None:
        """Ends now what is running; the record stays."""
        now = self._clock.now()
        for running in self._activations.filter(lambda a: a.user_id == user_id and a.active(now)):
            await self._activations.put(running.model_copy(update={"ends_at": now}))

    @staticmethod
    def _json(activation: RightActivation) -> dict[str, Any]:
        return {
            "id": activation.id,
            "permissions": sorted(activation.permissions),
            "reason": activation.reason,
            "starts_at": activation.starts_at.isoformat(),
            "ends_at": activation.ends_at.isoformat(),
        }
