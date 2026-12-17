import re

from aiohttp import web

from aios.entities.runners.host_access import HostAccess
from aios.entities.runners.runner import Runner
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.runners.install_script import InstallScript
from aios.runners.runner_join import RunnerJoin
from aios.runners.runner_registry import RunnerRegistry
from aios.storage.collection import Collection
from aios.web.public_address import PublicAddress
from aios.web.request_body import RequestBody
from aios.web.runner_request import RunnerRequest
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

NAME = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
LABEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,40}$")


class RunnerRoutes(WebRoutes):
    """Runners, for administrators only: a runner runs agents on a computer, with
    the Claude credentials of this ai-os.

    Making one, or asking for a new join token, answers the token and the one-line
    command once; only its hash is kept. Removing one ends its connection.
    """

    def __init__(
        self,
        runners: Collection[Runner],
        registry: RunnerRegistry,
        join: RunnerJoin,
        users: Collection[User],
        groups: Collection[Group],
        public_url: str | None,
    ) -> None:
        self._runners = runners
        self._registry = registry
        self._join = join
        self._users = users
        self._groups = groups
        self._address = PublicAddress(public_url)

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/runners", self._list)
        app.router.add_post("/api/runners", self._create)
        app.router.add_put("/api/runners/{name}", self._save)
        app.router.add_delete("/api/runners/{name}", self._delete)
        app.router.add_post("/api/runners/{name}/join", self._invite)

    async def _list(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        runners = sorted(self._runners.all(), key=lambda r: r.id)
        return web.json_response(
            {
                "runners": [self._row(r) for r in runners],
                # For finding the owner by name or address; administrators only.
                "users": sorted(
                    (
                        {
                            "id": u.id,
                            "name": u.name,
                            "email": (
                                account.address if (account := u.account_for("web")) else None
                            ),
                        }
                        for u in self._users.all()
                    ),
                    key=lambda u: str(u["name"]).casefold(),
                ),
                "groups": sorted(
                    ({"id": g.id, "name": g.name} for g in self._groups.all()),
                    key=lambda g: g["name"].casefold(),
                ),
                "access_levels": [a.value for a in HostAccess],
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        body = await RequestBody.parse(request, RunnerRequest)
        if not body.name or not NAME.match(body.name):
            raise web.HTTPBadRequest(text="a name is lower-case letters, digits and dashes")
        if self._runners.get(body.name) is not None:
            raise web.HTTPConflict(text=f"there is already a runner called {body.name}")
        runner = await self._store(
            Runner.model_validate({**body.model_dump(exclude={"name"}), "id": body.name})
        )
        return web.json_response(await self._invitation(request, runner), status=201)

    async def _save(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        current = self._existing(request)
        body = await RequestBody.parse(request, RunnerRequest)
        fields = body.model_dump(exclude={"name"}, exclude_unset=True)
        runner = await self._store(current.model_copy(update=fields))
        if not runner.enabled:
            self._registry.kick(runner.id)
        return web.json_response(self._row(runner))

    async def _delete(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        runner = self._existing(request)
        await self._runners.delete(runner.id)
        await self._join.forget(runner.id)
        self._registry.kick(runner.id)
        return web.json_response({"ok": True})

    async def _invite(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(await self._invitation(request, self._existing(request)))

    async def _invitation(self, request: web.Request, runner: Runner) -> dict:
        token = await self._join.invite(runner, created_by=WebAuth.caller(request).user.id)
        url = self._address.of(request, "")
        stored = self._runners.get(runner.id) or runner
        return {
            "runner": self._row(stored),
            "token": token,
            "command": InstallScript.command(url, token),
            "terminal_command": InstallScript.command(url, token, background=False),
            "uninstall_command": InstallScript.UNINSTALL,
        }

    async def _store(self, runner: Runner) -> Runner:
        bad = [label for label in runner.labels if not LABEL.match(label)]
        if bad:
            raise web.HTTPBadRequest(text=f"not a label: {', '.join(bad)}")
        if runner.owner_id is not None and self._users.get(runner.owner_id) is None:
            raise web.HTTPBadRequest(text=f"no such user: {runner.owner_id}")
        for root in [*runner.read_roots, *runner.write_roots]:
            if not root.startswith("/"):
                raise web.HTTPBadRequest(text=f"a folder is an absolute path: {root}")
        return await self._runners.put(
            runner.model_copy(update={"labels": sorted(set(runner.labels))})
        )

    def _row(self, runner: Runner) -> dict:
        link = self._registry.link(runner.id)
        online = link is not None and not link.closed
        return {
            **runner.model_dump(mode="json", exclude={"public_key"}),
            "name": runner.id,
            "joined": self._join.joined(runner),
            "join_pending": self._join.join_pending(runner),
            "online": online,
            "active": link.active if online and link else 0,
            "platform": link.platform if online and link else None,
            "version": link.version if online and link else None,
            "sandbox": link.sandbox if online and link else None,
        }

    def _existing(self, request: web.Request) -> Runner:
        runner = self._runners.get(request.match_info["name"])
        if runner is None:
            raise web.HTTPNotFound(text="no such runner")
        return runner
