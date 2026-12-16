from aiohttp import web

from aios.consolidation.consolidation_applier import ConsolidationApplier
from aios.consolidation.consolidation_approvers import ConsolidationApprovers
from aios.consolidation.consolidation_job import ConsolidationJob
from aios.consolidation.consolidation_preview import ConsolidationPreview
from aios.consolidation.consolidation_refused import ConsolidationRefused
from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.web.web_auth import WebAuth
from aios.web.web_routes import WebRoutes

LIMIT = 20


class MemoryConsolidationRoutes(WebRoutes):
    """Memory consolidation in the console.

    Everyone who may chat sees their own passes and decides, or undoes, the changes
    to their own memories; the changes touching shared memories are decided by
    `ConsolidationApprovers`' approvers, who see them under review. Administrators
    see everyone's passes, the schedule's state, and Run now."""

    def __init__(
        self,
        passes: Collection[ConsolidationPass],
        users: Collection[User],
        applier: ConsolidationApplier,
        approvers: ConsolidationApprovers,
        job: ConsolidationJob,
        preview: ConsolidationPreview,
    ) -> None:
        self._passes = passes
        self._users = users
        self._applier = applier
        self._approvers = approvers
        self._job = job
        self._preview = preview

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/memory-consolidation", self._list)
        app.router.add_get("/api/memory-consolidation/review", self._review)
        app.router.add_get("/api/memory-consolidation/status", self._status)
        app.router.add_post("/api/memory-consolidation/run", self._run)
        app.router.add_post(
            "/api/memory-consolidation/{pass_id}/{change_id}/{decision}", self._decide
        )

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        user_id = request.query.get("user") or caller.user.id
        if user_id != caller.user.id and not caller.can(Permission.ADMINISTER):
            raise web.HTTPForbidden(text="only your own passes")
        runs = sorted(
            self._passes.filter(lambda p: p.user_id == user_id),
            key=lambda p: p.started_at,
            reverse=True,
        )[:LIMIT]
        return web.json_response([self._shown(caller.user, run) for run in runs])

    async def _review(self, request: web.Request) -> web.Response:
        """Every change still waiting that the caller may decide, newest pass first."""
        caller = WebAuth.caller(request)
        rows = []
        for run in sorted(self._passes.all(), key=lambda p: p.started_at, reverse=True):
            for change in run.changes:
                if change.status is ConsolidationStatus.PENDING and self._approvers.may_decide(
                    caller.user, run, change
                ):
                    owner = self._users.get(run.user_id)
                    rows.append(
                        {
                            "pass_id": run.id,
                            "user_id": run.user_id,
                            "user_name": owner.name if owner else run.user_id,
                            "started_at": run.started_at.isoformat(),
                            "change": self._change(caller.user, run, change),
                        }
                    )
        return web.json_response(rows)

    async def _status(self, request: web.Request) -> web.Response:
        WebAuth.caller(request, Permission.ADMINISTER)
        return web.json_response(self._job.status())

    async def _run(self, request: web.Request) -> web.Response:
        """Runs a pass for every user at once with the saved settings, whether or not
        the schedule is on; answers straight away while it runs."""
        WebAuth.caller(request, Permission.ADMINISTER)
        if not self._job.start_now():
            raise web.HTTPConflict(text="a consolidation run is going on already")
        return web.json_response(self._job.status())

    async def _decide(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        run = self._passes.get(request.match_info["pass_id"])
        change = run.change(request.match_info["change_id"]) if run else None
        if run is None or change is None:
            raise web.HTTPNotFound(text="no such change")
        if not self._approvers.may_decide(caller.user, run, change):
            raise web.HTTPForbidden(text="you may not decide this change")
        decision = request.match_info["decision"]
        try:
            if decision == "accept":
                done = await self._applier.apply(run, change, by=caller.user)
            elif decision == "reject":
                done = await self._applier.reject(run, change, caller.user)
            elif decision == "undo":
                done = await self._applier.undo(run, change, caller.user)
            else:
                raise web.HTTPNotFound(text="accept, reject or undo")
        except ConsolidationRefused as exc:
            raise web.HTTPConflict(text=str(exc)) from exc
        current = self._passes.get(run.id) or run
        return web.json_response(self._change(caller.user, current, done))

    def _shown(self, viewer: User, run: ConsolidationPass) -> dict:
        shown = run.model_dump(mode="json", exclude={"changes"})
        shown["changes"] = [self._change(viewer, run, c) for c in run.changes]
        return shown

    def _change(self, viewer: User, run: ConsolidationPass, change: ConsolidationChange) -> dict:
        allowed = self._approvers.may_decide(viewer, run, change)
        shown = change.model_dump(mode="json", exclude={"seen", "version_ids"})
        shown["may_decide"] = allowed and change.status is ConsolidationStatus.PENDING
        shown["touched"] = self._preview.touched(viewer, change, allowed)
        shown["may_undo"] = (
            allowed and change.status.applied and bool(change.version_ids or change.created_id)
        )
        return shown
