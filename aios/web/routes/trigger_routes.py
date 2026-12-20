import asyncio
import logging

from aiohttp import web
from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.agent_unavailable_error import AgentUnavailableError
from aios.common.clock import Clock
from aios.conversations.thread_opener import ThreadOpener
from aios.entities.storages.storage import Storage
from aios.entities.triggers.trigger import Trigger
from aios.entities.triggers.trigger_run_start import TriggerRunStart
from aios.entities.users.permission import Permission
from aios.entities.users.reach import WEB
from aios.entities.users.reach_kind import ReachKind
from aios.entities.users.user import User
from aios.entities.workflows.workflow import Workflow
from aios.storage.collection import Collection
from aios.triggers.trigger_name import TriggerName
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.triggers.trigger_runner import TriggerRunner
from aios.triggers.trigger_timing import TriggerTiming
from aios.triggers.trigger_webhook_tokens import TriggerWebhookTokens
from aios.users.audience import Audience
from aios.users.authorizer import Authorizer
from aios.web.request_body import RequestBody
from aios.web.trigger_preview_request import TriggerPreviewRequest
from aios.web.trigger_request import TriggerRequest
from aios.web.trigger_update import TriggerUpdate
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes
from aios.workflows.run_factory import RunFactory

log = logging.getLogger(__name__)


class TriggerRoutes(WebRoutes):
    """Lists, creates, edits, switches, runs and deletes triggers. For
    `manage_triggers`: a run acts with its user's rights, so only administrators see
    and write triggers that run for someone else. Every save goes through the
    `Trigger` model, so a bad cron expression, time zone or user is refused here
    rather than at the next tick.

    Changing when a cron trigger runs counts from now: otherwise moving 07:00 to
    06:00 would make today's 06:00, already past, due at once.

    A trigger's webhook token (`TriggerWebhookTokens`) is made here and answered
    once, as `token`, when the webhook is turned on, renewed, or the trigger is given
    to another user (whose rights a run would then carry); the list shows only
    whether there is a webhook.

    Each trigger's runs (`TriggerRunLog`) are listed for whoever may see the trigger;
    the list of triggers carries each one's last run.

    A trigger is named when it is made (`name`, turned into a valid one by
    `TriggerName` if need be), and the name is its file; after that only Rename
    changes it. The console sees it as `name`; inside ai-os it is the trigger's id.

    A trigger that syncs a storage reads with its user's sign-in into a storage others
    read, so only who may set up syncs (`manage_sync`, a powerful right held only
    while activated) makes or changes one, for whomever they choose; that person is
    told when someone else chose them. The run itself checks no right.
    """

    def __init__(
        self,
        triggers: Collection[Trigger],
        timing: TriggerTiming,
        runner: TriggerRunner,
        clock: Clock,
        users: Collection[User],
        agents: AgentCatalog,
        audience: Audience,
        webhook_tokens: TriggerWebhookTokens,
        workflows: Collection[Workflow] | None = None,
        threads: ThreadOpener | None = None,
        runs: TriggerRunLog | None = None,
        storages: Collection[Storage] | None = None,
        authorizer: Authorizer | None = None,
    ) -> None:
        self._storages = storages
        self._webhook_tokens = webhook_tokens
        self._authorizer = authorizer
        self._runs = runs
        self._workflows = workflows
        self._threads = threads
        self._triggers = triggers
        self._timing = timing
        self._runner = runner
        self._clock = clock
        self._users = users
        self._agents = agents
        self._audience = audience
        self._tasks: set[asyncio.Task[None]] = set()

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/triggers", self._list)
        app.router.add_post("/api/triggers", self._create)
        app.router.add_post("/api/triggers/preview", self._preview)
        app.router.add_put("/api/triggers/{name}", self._save)
        app.router.add_patch("/api/triggers/{name}", self._update)
        app.router.add_post("/api/triggers/{name}/run", self._run)
        app.router.add_get("/api/triggers/{name}/runs", self._history)
        app.router.add_post("/api/triggers/{name}/webhook", self._renew_token)
        app.router.add_delete("/api/triggers/{name}", self._delete)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        admin = caller.can(Permission.ADMINISTER)
        syncs = caller.can(Permission.MANAGE_SYNC)
        now = self._clock.now()
        rows = []
        mine = [t for t in self._triggers.all() if self._may_touch(caller, t)]
        for trigger in sorted(mine, key=lambda s: s.id):
            upcoming = self._timing.next_after(trigger, now) if trigger.enabled else None
            last = self._runs.of(trigger.id, 1) if self._runs else []
            rows.append(
                {
                    "name": trigger.id,
                    **trigger.model_dump(mode="json", exclude={"id"}),
                    "next_run": upcoming.isoformat() if upcoming else None,
                    "last_run": last[0].model_dump(mode="json") if last else None,
                }
            )
        return web.json_response(
            {
                "triggers": rows,
                "users": [
                    {
                        "id": u.id,
                        "name": u.name,
                        "team_ids": u.team_ids,
                        "channels": self._chat_channels(u),
                    }
                    for u in (self._users.all() if admin or syncs else [caller.user])
                ],
                "agents": [
                    a.name
                    for a in self._agents.delegates()
                    if admin or self._audience.includes(caller.user, a.available_to)
                ],
                "storages": [
                    {"id": sp.id, "title": sp.title, "url": sp.sync.url if sp.sync else None}
                    for sp in sorted(
                        self._storages.all() if self._storages else [], key=lambda x: x.id
                    )
                    if syncs and sp.sync is not None
                ],
                "workflows": [
                    {"id": w.id, "inputs": w.inputs}
                    for w in sorted(
                        self._workflows.all() if self._workflows else [], key=lambda w: w.id
                    )
                    if admin or self._audience.includes(caller.user, w.available_to)
                ],
            }
        )

    async def _preview(self, request: web.Request) -> web.Response:
        """When a schedule being edited would run next, in its own time zone."""
        WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        body = await RequestBody.parse(request, TriggerPreviewRequest)
        try:
            times = self._timing.upcoming(body.cron, body.timezone, self._clock.now(), 5)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response({"next": [t.isoformat() for t in times]})

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        body = await RequestBody.parse(request, TriggerRequest)
        self._check_user(caller, body)
        self._check_sync(caller, body, None)
        name = self._new_name(body)
        trigger = self._build({**self._fields(body), "id": name, "created_at": self._clock.now()})
        if self._triggers.get(name) is not None:  # after the rest is checked
            raise web.HTTPConflict(text=f"there is a trigger called {name} already")
        await self._triggers.put(trigger)
        await self._tell_sync_user(caller, trigger, None)
        token = (
            await self._webhook_tokens.issue(trigger, caller.user.id) if trigger.webhook else None
        )
        return web.json_response({"name": trigger.id, "token": token}, status=201)

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        current = self._get(request, caller)
        body = await RequestBody.parse(request, TriggerRequest)
        self._check_user(caller, body)
        self._check_sync(caller, body, current)
        fields = self._fields(body)
        if body.once_at is not None:
            fields["last_fired_at"] = None  # a one-off fires while this is unset
        elif body.cron != current.cron or body.timezone != current.timezone:
            fields["last_fired_at"] = self._clock.now()
        trigger = self._build({**current.model_dump(), **fields})
        await self._triggers.put(trigger)
        await self._tell_sync_user(caller, trigger, current)
        token = None
        if not trigger.webhook:
            await self._webhook_tokens.forget(trigger)
        elif not current.webhook or trigger.user_id != current.user_id:
            token = await self._webhook_tokens.issue(trigger, caller.user.id)
        return web.json_response({"ok": True, "token": token})

    def _new_name(self, body: TriggerRequest) -> str:
        if not body.name or not body.name.strip():
            raise web.HTTPBadRequest(text="a new trigger needs a `name`")
        name = body.name.strip()
        if not TriggerName.valid(name):
            name = TriggerName.of(name)
        if not TriggerName.valid(name):
            raise web.HTTPBadRequest(
                text=f"{name!r} is no trigger name: lower-case letters, digits and -, "
                "starting with a letter or digit, at most 64"
            )
        return name

    @staticmethod
    def _fields(body: TriggerRequest) -> dict[str, object]:
        """The request as `Trigger` fields. The name is not one of them: it is set
        once, when the trigger is made."""
        return body.model_dump(exclude={"name"})

    async def _renew_token(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        trigger = self._get(request, caller)
        if not trigger.webhook:
            trigger = trigger.model_copy(update={"webhook": True})
            await self._triggers.put(trigger)
        return web.json_response(
            {"token": await self._webhook_tokens.issue(trigger, caller.user.id)}
        )

    def _chat_channels(self, user: User) -> list[str]:
        """Where a run of theirs could open besides the console."""
        if self._threads is None:
            return []
        return [name for name in self._threads.reachable(user) if name != WEB]

    def _check_channels(self, channels: object) -> None:
        if not channels:
            return
        known = self._threads.starting() if self._threads else []
        unknown = [name for name in channels if name not in known or name == WEB]  # type: ignore[attr-defined]
        if unknown:
            raise web.HTTPBadRequest(
                text=f"a run cannot be opened on {', '.join(unknown)}: not a chat channel "
                "that is on and can start a conversation"
            )

    def _check_sync(self, caller: WebCaller, body: TriggerRequest, current: Trigger | None) -> None:
        if not body.sync and (current is None or current.sync is None):
            return
        if not caller.can(Permission.MANAGE_SYNC):
            raise web.HTTPForbidden(
                text="only who may set up syncs (manage_sync) makes or changes a sync trigger"
            )
        if not body.sync:
            return
        storage = self._storages.get(body.sync) if self._storages else None
        if storage is None or storage.sync is None:
            raise web.HTTPBadRequest(text=f"the storage {body.sync} mirrors no folder")
        if self._users.get(body.user_id) is None:
            raise web.HTTPBadRequest(text="no such user")

    def _build(self, data: dict[str, object]) -> Trigger:
        user = self._users.get(str(data["user_id"]))
        if user is None:
            raise web.HTTPBadRequest(text="no such user")
        if data.get("team_id") and data["team_id"] not in user.team_ids:
            raise web.HTTPBadRequest(
                text=f"{user.name} is not in the team {data['team_id']}: a run is shared only "
                "with a team of the user it runs for"
            )
        if data.get("sync"):
            data = {
                **data,
                "agent": None,
                "prompt": "",
                "channels": None,
                "workflow": None,
                "inputs": {},
                "quiet": False,
            }
            try:
                return Trigger.model_validate(data)
            except (ValueError, KeyError, ValidationError) as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        data = {**data, "sync": None}
        if data.get("workflow"):
            self._check_workflow(str(data["workflow"]), user, data.get("inputs") or {})  # type: ignore[arg-type]
            data = {**data, "agent": None, "prompt": "", "channels": None}
            try:
                return Trigger.model_validate(data)
            except (ValueError, KeyError, ValidationError) as exc:
                raise web.HTTPBadRequest(text=str(exc)) from exc
        data = {**data, "workflow": None, "inputs": {}}
        self._check_channels(data.get("channels"))
        if data.get("agent") == AgentCatalog.ORCHESTRATOR:
            data = {**data, "agent": None}
        try:
            main = self._agents.main(data.get("agent"))  # type: ignore[arg-type]
        except AgentUnavailableError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        if data.get("agent") is not None and not self._audience.includes(user, main.available_to):
            raise web.HTTPBadRequest(
                text=f"the agent {main.id} is not available to {user.name}, "
                "who the trigger runs for"
            )
        try:
            return Trigger.model_validate(data)
        except (ValueError, KeyError, ValidationError) as exc:  # KeyError: unknown zone
            raise web.HTTPBadRequest(text=str(exc)) from exc

    def _check_workflow(self, name: str, user: User, inputs: dict[str, object]) -> None:
        workflow = self._workflows.get(name) if self._workflows else None
        if workflow is None:
            raise web.HTTPBadRequest(text=f"no workflow called {name!r}")
        if not self._audience.includes(user, workflow.available_to):
            raise web.HTTPBadRequest(
                text=f"the workflow {name} is not available to {user.name}, "
                "who the trigger runs for"
            )
        problems = RunFactory.problems(workflow, dict(inputs))
        if problems:
            raise web.HTTPBadRequest(text=f"the inputs do not fit {name}: {'; '.join(problems)}")

    async def _update(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        trigger = self._get(request, caller)
        body = await RequestBody.parse(request, TriggerUpdate)
        await self._triggers.put(trigger.model_copy(update={"enabled": body.enabled}))
        return web.json_response({"ok": True})

    async def _run(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        task = asyncio.create_task(
            self._runner.run(self._get(request, caller), started_by=TriggerRunStart.CONSOLE)
        )
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return web.json_response({"ok": True}, status=202)

    async def _history(self, request: web.Request) -> web.Response:
        """A trigger's runs, the latest first (`limit`, at most 200)."""
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        trigger = self._get(request, caller)
        try:
            limit = max(1, min(int(request.query.get("limit", "50")), 200))
        except ValueError as exc:
            raise web.HTTPBadRequest(text="limit is a number") from exc
        runs = self._runs.of(trigger.id, limit) if self._runs else []
        return web.json_response({"runs": [r.model_dump(mode="json") for r in runs]})

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller_any(request, Permission.MANAGE_TRIGGERS, Permission.MANAGE_SYNC)
        trigger = self._get(request, caller)
        await self._triggers.delete(trigger.id)
        await self._webhook_tokens.forget(trigger)
        return web.json_response({"ok": True})

    def _get(self, request: web.Request, caller: WebCaller) -> Trigger:
        trigger = self._triggers.get(request.match_info["name"])
        if trigger is None or not self._may_touch(caller, trigger):
            raise web.HTTPNotFound(text="no such trigger")
        return trigger

    @staticmethod
    def _may_touch(caller: WebCaller, trigger: Trigger) -> bool:
        """A run acts with its user's rights: only administrators write anyone else's,
        and whoever sets up syncs (`manage_sync`) a sync trigger, whoever it runs for."""
        if trigger.sync is not None:
            return caller.can(Permission.MANAGE_SYNC)
        if not caller.can(Permission.MANAGE_TRIGGERS):
            return False
        return trigger.user_id == caller.user.id or caller.can(Permission.ADMINISTER)

    def _check_user(self, caller: WebCaller, body: TriggerRequest) -> None:
        if body.sync:
            return  # `_check_sync`: whoever sets up syncs chooses whose sign-in it reads with
        if not caller.can(Permission.MANAGE_TRIGGERS):
            raise web.HTTPForbidden(text="needs the manage_triggers permission")
        if body.user_id != caller.user.id and not caller.can(Permission.ADMINISTER):
            raise web.HTTPForbidden(
                text="only an administrator makes a trigger run for someone else"
            )

    async def _tell_sync_user(
        self, caller: WebCaller, trigger: Trigger, before: Trigger | None
    ) -> None:
        """Tells whoever a sync now reads with, when someone else chose them: their
        files go into a shared storage."""
        if trigger.sync is None or trigger.user_id == caller.user.id:
            return
        if before is not None and before.sync == trigger.sync and before.user_id == trigger.user_id:
            return
        user = self._users.get(trigger.user_id)
        storage = self._storages.get(trigger.sync) if self._storages else None
        if user is None or self._threads is None:
            return
        source = storage.sync if storage is not None else None
        where = (
            f"{source.url} into the storage {storage.title or storage.id}"
            if storage is not None and source is not None
            else f"into the storage {trigger.sync}"
        )
        text = (
            f"{caller.user.name} set up a sync that reads with your sign-in to "
            f"{source.connector if source else 'a connector'}: {where}. Ask them, or an "
            "administrator, if that is not what you want."
        )
        try:
            await self._threads.open(user, text, kind=ReachKind.SYSTEM)
        except Exception:
            log.exception("could not tell %s of a sync with their sign-in", user.id)
