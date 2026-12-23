from collections.abc import Callable

from aiohttp import web

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.catalog_error import CatalogError
from aios.agents.skill_catalog import SkillCatalog
from aios.entities.agents.agent import Agent
from aios.entities.skills.skill import Skill
from aios.entities.users.permission import Permission
from aios.web.agent_edit_scope import AgentEditScope
from aios.web.request_body import RequestBody
from aios.web.skill_request import SkillRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class SkillRoutes(WebRoutes):
    """Skills: add, edit, delete. For `manage_skills`. Which agent may use a skill
    is set on the agent; deleting a skill takes it off every agent.

    A change is a file in the configuration repository, which the CLI reads, so it
    applies to the next turn. The skills themselves are listed with the agents (`GET /api/agents`).

    Without `administer`, a skill is changed only if every agent using it is one the
    caller may edit (`AgentEditScope.may_edit`), and deleted only if every such agent
    is one they may delete (`may_change`): a skill is part of those agents'
    instructions.
    """

    def __init__(self, skills: SkillCatalog, agents: AgentCatalog, scope: AgentEditScope) -> None:
        self._scope = scope
        self._skills = skills
        self._agents = agents

    def register(self, app: web.Application) -> None:
        app.router.add_post("/api/skills", self._create)
        app.router.add_put("/api/skills/{name}", self._save)
        app.router.add_delete("/api/skills/{name}", self._delete)

    async def _create(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.MANAGE_SKILLS)
        body = await RequestBody.parse(request, SkillRequest)
        if not body.name:
            raise web.HTTPBadRequest(text="a new skill needs a name")
        if self._skills.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a skill called {body.name}")
        return web.json_response(await self._store(body.name, body), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_SKILLS)
        name = self._changeable(caller, request, self._scope.may_edit)
        return web.json_response(
            await self._store(name, await RequestBody.parse(request, SkillRequest))
        )

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_SKILLS)
        name = self._changeable(caller, request, self._scope.may_change)
        await self._skills.delete(name)
        for agent in self._agents.all():
            if name in agent.skills:
                skills = [s for s in agent.skills if s != name]
                await self._agents.save(agent.model_copy(update={"skills": skills}))
        return web.json_response({"ok": True})

    async def _store(self, name: str, body: SkillRequest) -> dict:
        try:
            skill = await self._skills.save(
                Skill(id=name, description=body.description, content=body.content)
            )
        except CatalogError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return {**skill.model_dump(), "name": skill.id}

    def _changeable(
        self,
        caller: WebCaller,
        request: web.Request,
        check: Callable[[WebCaller, Agent], str | None],
    ) -> str:
        name = self._existing(request)
        for agent in self._agents.all():
            if name in agent.skills:
                problem = check(caller, agent)
                if problem:
                    raise web.HTTPForbidden(text=f"{name} is a skill of {agent.id}: {problem}")
        return name

    def _existing(self, request: web.Request) -> str:
        name = request.match_info["name"]
        if self._skills.get(name) is None:
            raise web.HTTPNotFound(text="no such skill")
        return name
