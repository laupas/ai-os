import re

from aiohttp import web
from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.embeds.embed import Embed
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.storage.collection import Collection
from aios.web.embed_request import EmbedRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

NAME = re.compile(r"^[a-z][a-z0-9-]*$")


class EmbedSettingsRoutes(WebRoutes):
    """Embedded chats: list, add, edit, delete. Administrators only, since an
    embed decides which sites may frame the chat and who reaches which agent there.

    An embed is a file in the configuration repository and applies at once. Its
    agent must exist and may be neither the orchestrator nor the configurator: a
    frame on another site gets one agent for one purpose, with its grants, and never
    the one that changes ai-os itself.
    """

    NOT_EMBEDDABLE = frozenset({AgentCatalog.ORCHESTRATOR, AgentCatalog.CONFIGURATOR})

    def __init__(
        self,
        embeds: Collection[Embed],
        agents: AgentCatalog,
        groups: Collection[Group],
        own_login: bool,
    ) -> None:
        self._embeds = embeds
        self._agents = agents
        self._groups = groups
        self._own_login = own_login

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/embeds", self._list)
        app.router.add_post("/api/embeds", self._create)
        app.router.add_put("/api/embeds/{name}", self._save)
        app.router.add_delete("/api/embeds/{name}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(
            {
                "own_login": self._own_login,
                "agents": sorted(
                    a.id for a in self._agents.delegates() if a.id not in self.NOT_EMBEDDABLE
                ),
                "groups": [{"id": g.id, "name": g.name} for g in self._groups.all()],
                "embeds": [self._row(e) for e in sorted(self._embeds.all(), key=lambda e: e.id)],
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, EmbedRequest)
        if not body.name or not NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name of lower-case letters, digits and dashes")
        if self._embeds.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already an embedded chat called {body.name}")
        stored = await self._embeds.put(self._embed(body.name, body))
        return web.json_response(self._row(stored), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        name = self._existing(request)
        body = await RequestBody.parse(request, EmbedRequest)
        return web.json_response(self._row(await self._embeds.put(self._embed(name, body))))

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        await self._embeds.delete(self._existing(request))
        return web.json_response({"ok": True})

    def _embed(self, name: str, body: EmbedRequest) -> Embed:
        try:
            embed = Embed(id=name, **body.model_dump(exclude={"name"}))
        except ValidationError as exc:
            problems = "; ".join(e["msg"].removeprefix("Value error, ") for e in exc.errors())
            raise web.HTTPBadRequest(text=problems) from exc
        if embed.agent == AgentCatalog.ORCHESTRATOR:
            raise web.HTTPBadRequest(
                text="an embedded chat talks to one agent, not the orchestrator"
            )
        if self._agents.get(embed.agent) is None:
            raise web.HTTPBadRequest(text=f"there is no agent called {embed.agent}")
        return embed

    @staticmethod
    def _row(embed: Embed) -> dict:
        return {
            **embed.model_dump(mode="json", exclude={"id"}),
            "name": embed.id,
            "path": f"/embed/{embed.id}",
        }

    def _existing(self, request: web.Request) -> str:
        name = request.match_info["name"]
        if self._embeds.get(name) is None:
            raise web.HTTPNotFound(text="no such embedded chat")
        return name
