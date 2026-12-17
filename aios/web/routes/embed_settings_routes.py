import re

from aiohttp import web
from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.entities.embeds.embed import Embed
from aios.entities.tokens.token_kind import TokenKind
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.knowledge.knowledge_access import KnowledgeAccess
from aios.storage.collection import Collection
from aios.tokens.api_tokens import ApiTokens
from aios.web.embed.embed_access import EmbedAccess
from aios.web.embed.guest_accounts import GuestAccounts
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
    the one that changes ai-os itself. An anonymous embed's guest user must exist and
    hold no right but chatting; it gets the account its visitors write from
    (`GuestAccounts`). The knowledge collections it answers from must exist, be
    on and be granted to its agent.
    """

    NOT_EMBEDDABLE = frozenset({AgentCatalog.ORCHESTRATOR, AgentCatalog.CONFIGURATOR})

    def __init__(
        self,
        embeds: Collection[Embed],
        agents: AgentCatalog,
        groups: Collection[Group],
        own_login: bool,
        users: Collection[User],
        access: EmbedAccess,
        guests: GuestAccounts,
        knowledge: KnowledgeAccess | None = None,
        tokens: ApiTokens | None = None,
    ) -> None:
        self._knowledge = knowledge
        self._tokens = tokens
        self._users = users
        self._access = access
        self._guests = guests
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
                "knowledge": self._collections(),
                "users": [
                    {"id": u.id, "name": u.name}
                    for u in sorted(self._users.all(), key=lambda u: u.name.casefold())
                ],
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
        await self._guests.assign(stored)
        return web.json_response(self._row(stored), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        name = self._existing(request)
        body = await RequestBody.parse(request, EmbedRequest)
        stored = await self._embeds.put(self._embed(name, body))
        await self._guests.assign(stored)
        return web.json_response(self._row(stored))

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        name = self._existing(request)
        await self._embeds.delete(name)
        await self._guests.remove(name)
        if self._tokens is not None:  # a new embed of the same name starts signed out
            await self._tokens.revoke_subject(TokenKind.EMBED, name)
        return web.json_response({"ok": True})

    def _embed(self, name: str, body: EmbedRequest) -> Embed:
        try:
            embed = Embed(id=name, **body.model_dump(exclude={"name"}))
        except ValidationError as exc:
            problems = "; ".join(e["msg"].removeprefix("Value error, ") for e in exc.errors())
            raise web.HTTPBadRequest(text=problems) from exc
        if embed.agent in self.NOT_EMBEDDABLE:
            raise web.HTTPBadRequest(
                text="an embedded chat talks to one agent, neither the orchestrator nor "
                "the configurator"
            )
        if self._agents.get(embed.agent) is None:
            raise web.HTTPBadRequest(text=f"there is no agent called {embed.agent}")
        if self._knowledge is not None:
            problem = self._knowledge.embed_problem(embed, None)
            if problem is not None:
                raise web.HTTPBadRequest(text=problem)
        if embed.anonymous:
            guest = self._users.get(embed.guest_user or "")
            if guest is None:
                raise web.HTTPBadRequest(text=f"there is no user {embed.guest_user}")
            problem = self._access.guest_problem(guest, embed)
            if problem is not None:
                raise web.HTTPBadRequest(text=problem)
        return embed

    def _collections(self) -> list[dict]:
        """The knowledge collections an embed may answer from, with the agents
        granted each: the console offers those of the chosen agent."""
        if self._knowledge is None:
            return []
        return [
            {"name": c.id, "title": c.title, "agents": c.agents, "enabled": c.enabled}
            for c in self._knowledge.all()
        ]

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
