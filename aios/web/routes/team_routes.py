import re

from aiohttp import web

from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.team_guard import TeamGuard
from aios.web.request_body import RequestBody
from aios.web.team_request import TeamRequest
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes

TEAM_ID = re.compile(r"^[a-z][a-z0-9_-]{0,40}$")
TEAM_ID_CHARS = re.compile(r"[^a-z0-9_-]+")


class TeamRoutes(WebRoutes):
    """Teams and who is in them.

    Everyone signed in reads the teams they are in (what they can share with and
    make things available to), with their members' names but not their ids;
    `manage_teams` reads all of them and is the only
    right that makes, changes or deletes a team or changes who is in it; in a team
    where somebody answers its questions (`approve_team`), only an administrator
    changes who is in it (`TeamGuard`). Membership is
    kept on each user (`team_ids`), so saving a team's members writes those users.
    A team is deleted only once no memory is shared with it; conversations shared
    with it are unshared, so a later team of the same id does not inherit them."""

    def __init__(
        self,
        teams: Collection[Team],
        users: Collection[User],
        memories: Collection[Memory],
        conversations: Collection[Conversation],
        guard: TeamGuard | None = None,
    ) -> None:
        self._guard = guard
        self._teams = teams
        self._users = users
        self._memories = memories
        self._conversations = conversations

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/teams", self._list)
        app.router.add_post("/api/teams", self._create)
        app.router.add_put("/api/teams/{id}", self._save)
        app.router.add_delete("/api/teams/{id}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        teams = sorted(self._teams.all(), key=lambda t: t.name.casefold())
        manages = caller.can(Permission.MANAGE_TEAMS)
        if not manages:
            teams = [t for t in teams if t.id in caller.user.team_ids]
        return web.json_response({"teams": [self._row(t, ids=manages) for t in teams]})

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_TEAMS)
        body = await RequestBody.parse(request, TeamRequest)
        team_id = body.id or TEAM_ID_CHARS.sub("_", body.name.strip().lower()).strip("_")
        if not TEAM_ID.match(team_id):
            raise web.HTTPBadRequest(text="a team id is lower-case letters, digits, _ and -")
        if self._teams.get(team_id) is not None:
            raise web.HTTPConflict(text=f"there is already a team {team_id}")
        self._check_members(body.member_ids)
        self._check_guard(caller, team_id, body.member_ids)
        team = await self._teams.put(
            Team(id=team_id, name=body.name.strip(), description=body.description)
        )
        await self._set_members(team.id, body.member_ids)
        return web.json_response(self._row(team), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_TEAMS)
        team = self._team(request)
        body = await RequestBody.parse(request, TeamRequest)
        self._check_members(body.member_ids)
        self._check_guard(caller, team.id, body.member_ids)
        team = await self._teams.put(
            team.model_copy(update={"name": body.name.strip(), "description": body.description})
        )
        await self._set_members(team.id, body.member_ids)
        return web.json_response(self._row(team))

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_TEAMS)
        team = self._team(request)
        self._check_guard(caller, team.id, [])
        shared = self._memories.filter(lambda m: m.team_id == team.id)
        if shared:
            raise web.HTTPConflict(
                text=f"{len(shared)} memories are shared with {team.name}; "
                "delete them or move them first"
            )
        await self._set_members(team.id, [])
        for conversation in self._conversations.filter(lambda c: team.id in c.team_ids):
            await self._conversations.put(
                conversation.model_copy(
                    update={"team_ids": [t for t in conversation.team_ids if t != team.id]}
                )
            )
        await self._teams.delete(team.id)
        return web.json_response({"ok": True})

    def _team(self, request: web.Request) -> Team:
        team = self._teams.get(request.match_info["id"])
        if team is None:
            raise web.HTTPNotFound(text="no such team")
        return team

    def _check_guard(self, caller: WebCaller, team_id: str, member_ids: list[str]) -> None:
        """Who is in a team with somebody answering its questions changes only by an
        administrator (`TeamGuard`)."""
        if self._guard is None or caller.can(Permission.ADMINISTER):
            return
        wanted = set(member_ids)
        changed = [u for u in self._users.all() if (team_id in u.team_ids) != (u.id in wanted)]
        if not changed:
            return
        refused = self._guard.refusal({team_id}, changed)
        if refused is not None:
            raise web.HTTPForbidden(text=refused)

    def _check_members(self, member_ids: list[str]) -> None:
        unknown = [u for u in member_ids if self._users.get(u) is None]
        if unknown:
            raise web.HTTPBadRequest(text=f"no such user: {', '.join(unknown)}")

    async def _set_members(self, team_id: str, member_ids: list[str]) -> None:
        wanted = set(member_ids)
        for user in self._users.all():
            inside = team_id in user.team_ids
            if inside == (user.id in wanted):
                continue
            team_ids = (
                [*user.team_ids, team_id]
                if not inside
                else [t for t in user.team_ids if t != team_id]
            )
            await self._users.put(user.model_copy(update={"team_ids": team_ids}))

    def _row(self, team: Team, ids: bool = True) -> dict[str, object]:
        """A team with its members. Their ids only for `manage_teams`, who edits
        them; a member sees the names of the people they share it with."""
        members = sorted(
            (u for u in self._users.all() if team.id in u.team_ids),
            key=lambda u: u.name.casefold(),
        )
        return {
            **team.model_dump(mode="json"),
            "members": [{"id": u.id, "name": u.name} if ids else {"name": u.name} for u in members],
        }
