from aiohttp import web

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.entities.memories.memory import Memory
from aios.entities.memories.memory_source import MemorySource
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.memory_merge_request import MemoryMergeRequest
from aios.web.memory_request import MemoryRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class MemoryRoutes(WebRoutes):
    """What ai-os remembers: list, add, edit, merge, delete, each memory one user's or
    shared, and what of them goes into a user's turns.

    Everyone who may chat sees their own memories and the shared ones, and writes
    their own; writing a shared one needs the collection's write right
    (`manage_shared_memories`), since it goes into every user's turns, and is the
    same right that approves an agent writing one. A team's memories go into its
    members' turns: every member sees and writes them. Administrators see and write
    everyone's. The list names only the caller as a user (all users for an
    administrator), and who wrote a shared memory only to someone sharing a team
    with them, so it tells a member nothing about the rest of the workspace."""

    def __init__(
        self,
        memories: Collection[Memory],
        users: Collection[User],
        ids: IdGenerator,
        clock: Clock,
        section: MemoryPromptSection,
        teams: Collection[Team] | None = None,
    ) -> None:
        self._teams = teams
        self._memories = memories
        self._users = users
        self._ids = ids
        self._clock = clock
        self._section = section

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/memories", self._list)
        app.router.add_post("/api/memories", self._create)
        app.router.add_post("/api/memories/merge", self._merge)
        app.router.add_get("/api/memories/prompt", self._prompt)
        app.router.add_put("/api/memories/{id}", self._update)
        app.router.add_delete("/api/memories/{id}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        visible = [m for m in self._memories.all() if self._may_read(caller, m)]
        rows = sorted(visible, key=lambda m: m.created_at, reverse=True)
        if caller.can(Permission.ADMINISTER):
            owners = sorted(self._users.all(), key=lambda u: u.name.lower())
        else:
            owners = [caller.user]
        return web.json_response(
            {
                "memories": [
                    {
                        **self._row(caller, m),
                        "editable": self._may_write(caller, m),
                        "written_by": self._writer_name(caller, m),
                    }
                    for m in rows
                ],
                "users": [{"id": u.id, "name": u.name} for u in owners],
                "teams": [{"id": t.id, "name": t.name} for t in self._readable_teams(caller)],
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await self._body(request, caller, MemoryRequest)
        memory = await self._memories.put(
            Memory(
                id=self._ids.new_id(),
                created_at=self._clock.now(),
                source=self._source(caller),
                **body.model_dump(),
            )
        )
        return web.json_response(memory.model_dump(mode="json"), status=201)

    async def _update(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        memory = self._writable(request.match_info["id"], caller)
        body = await self._body(request, caller, MemoryRequest)
        updated = await self._memories.put(self._changed(memory, body, caller))
        return web.json_response(updated.model_dump(mode="json"))

    async def _merge(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await self._body(request, caller, MemoryMergeRequest)
        ids = list(dict.fromkeys(body.ids))
        if len(ids) < 2:
            raise web.HTTPBadRequest(text="merging takes two memories or more")
        # Every one is checked before anything is written.
        kept, *merged = [self._writable(i, caller) for i in ids]
        fields = body.model_dump(exclude={"ids"})
        kept = kept.model_copy(update={"created_at": min(m.created_at for m in [kept, *merged])})
        result = await self._memories.put(
            self._changed(kept, MemoryRequest.model_validate(fields), caller)
        )
        for memory in merged:
            await self._memories.delete(memory.id)
        return web.json_response(result.model_dump(mode="json"))

    async def _prompt(self, request: web.Request) -> web.Response:
        """What a user's turns are told of the memories, before their message adds
        what it names."""
        caller = WebAuth.caller(request)
        user_id = request.query.get("user_id") or caller.user.id
        if user_id != caller.user.id and not caller.can(Permission.ADMINISTER):
            raise web.HTTPForbidden(text="only an administrator sees another user's prompt")
        user = self._users.get(user_id)
        if user is None:
            raise web.HTTPNotFound(text="no such user")
        return web.json_response({"text": "\n".join(self._section.lines(user)).strip()})

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        await self._memories.delete(self._writable(request.match_info["id"], caller).id)
        return web.json_response({"ok": True})

    def _changed(self, memory: Memory, body: MemoryRequest, caller: WebCaller) -> Memory:
        return memory.model_copy(
            update={
                **body.model_dump(),
                "updated_at": self._clock.now(),
                "source": self._source(caller),
            }
        )

    @staticmethod
    def _row(caller: WebCaller, memory: Memory) -> dict[str, object]:
        """A memory as the list shows it. Who last wrote a shared one is another
        user's id: only an administrator gets it, anyone else only their own."""
        row = memory.model_dump(mode="json")
        source = row.get("source")
        if (
            isinstance(source, dict)
            and source.get("user_id") not in (None, caller.user.id)
            and not caller.can(Permission.ADMINISTER)
        ):
            row["source"] = {**source, "user_id": None}
        return row

    def _writer_name(self, caller: WebCaller, memory: Memory) -> str | None:
        """The name of whoever last wrote `memory`, if not its owner, for an
        administrator or someone sharing a team with them; otherwise None."""
        writer_id = memory.source.user_id if memory.source else None
        if writer_id is None or writer_id == memory.user_id:
            return None
        writer = self._users.get(writer_id)
        if writer is None:
            return None
        if (
            writer.id == caller.user.id
            or caller.can(Permission.ADMINISTER)
            or set(writer.team_ids) & set(caller.user.team_ids)
        ):
            return writer.name
        return None

    @staticmethod
    def _source(caller: WebCaller) -> MemorySource:
        return MemorySource(channel="console", user_id=caller.user.id)

    def _readable_teams(self, caller: WebCaller) -> list[Team]:
        """The teams whose memories the caller sees: their own, or all for an
        administrator."""
        teams = sorted(self._teams.all() if self._teams else [], key=lambda t: t.name.casefold())
        if caller.can(Permission.ADMINISTER):
            return teams
        return [t for t in teams if t.id in caller.user.team_ids]

    def _may_read(self, caller: WebCaller, memory: Memory) -> bool:
        return caller.can(Permission.ADMINISTER) or memory.visible_to(caller.user)

    def _may_write(self, caller: WebCaller, memory: Memory | MemoryRequest) -> bool:
        """Whether the caller may write a memory of `memory`'s owner: a user, a team,
        or (neither) every user."""
        if caller.can(Permission.ADMINISTER) or memory.user_id == caller.user.id:
            return True
        if memory.user_id is not None:
            return False
        if memory.team_id is not None:
            return memory.team_id in caller.user.team_ids
        return caller.can(self._memories.definition.write_permission)

    def _writable(self, memory_id: str, caller: WebCaller) -> Memory:
        memory = self._memories.get(memory_id)
        if memory is None or not self._may_read(caller, memory):
            raise web.HTTPNotFound(text="no such memory")
        if not self._may_write(caller, memory):
            raise web.HTTPForbidden(text="you may not change this memory")
        return memory

    async def _body[R: MemoryRequest](
        self, request: web.Request, caller: WebCaller, model: type[R]
    ) -> R:
        body = await RequestBody.parse(request, model)
        if body.user_id is not None and self._users.get(body.user_id) is None:
            raise web.HTTPBadRequest(text="no such user")
        if body.user_id is not None and body.team_id is not None:
            raise web.HTTPBadRequest(text="a memory is a user's or a team's, not both")
        if body.team_id is not None and (
            self._teams is None or self._teams.get(body.team_id) is None
        ):
            raise web.HTTPBadRequest(text="no such team")
        if not self._may_write(caller, body):
            if body.team_id is not None:
                text = "only the team's members write its memories"
            elif body.user_id is None:
                text = "a memory shared with everyone needs manage_shared_memories"
            else:
                text = "only an administrator writes another user's memories"
            raise web.HTTPForbidden(text=text)
        return body
