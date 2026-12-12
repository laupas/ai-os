import re
from typing import Any

from aiohttp import web
from pydantic import ValidationError

from aios.agents.agent_catalog import AgentCatalog
from aios.common.clock import Clock
from aios.engine.turn_failed_error import TurnFailedError
from aios.entities.users.audience_entry import EVERYONE
from aios.entities.users.group import Group
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.entities.webhooks.webhook_destination import WebhookDestination
from aios.entities.workflows.step_kind import StepKind
from aios.entities.workflows.step_sample import StepSample
from aios.entities.workflows.step_status import StepStatus
from aios.entities.workflows.workflow import Workflow
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.entities.workflows.workflow_samples import WorkflowSamples
from aios.messaging.sender_directory import SenderDirectory
from aios.storage.collection import Collection
from aios.users.audience import Audience
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes
from aios.web.workflow_inputs_request import WorkflowInputsRequest
from aios.web.workflow_issue import WorkflowIssue
from aios.web.workflow_issues import WorkflowIssues
from aios.web.workflow_restart_request import WorkflowRestartRequest
from aios.web.workflow_run_request import WorkflowRunRequest
from aios.web.workflow_save_request import WorkflowSaveRequest
from aios.web.workflow_test_request import WorkflowTestRequest
from aios.workflows.run_declined_error import RunDeclinedError
from aios.workflows.step_failed_error import StepFailedError
from aios.workflows.step_tester import StepTester
from aios.workflows.workflow_checker import WorkflowChecker
from aios.workflows.workflow_runner import WorkflowRunner
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_yaml import WorkflowYaml

NAME = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")

RUN_LIST_LIMIT = 200


class WorkflowRoutes(WebRoutes):
    """Workflows and their runs.

    Everyone who may chat sees and starts the workflows available to them;
    `manage_workflows` sees all of them and writes them. Without `administer`, a
    save may make a workflow available only to the caller's own groups and teams
    or to everyone (what it named before stays), and a manager changes or deletes
    only a workflow available to them, whose agents and workflows are too: a run
    acts as whoever starts it, so a workflow someone else runs must not do what
    its editor could not. Example data from testing a step is the tester's own.

    Runs hold what their steps were given and answered, so each user sees their
    own runs and administrators all of them.
    """

    def __init__(
        self,
        workflows: Collection[Workflow],
        runs: Collection[WorkflowRun],
        runner: WorkflowRunner,
        checker: WorkflowChecker,
        users: Collection[User],
        agents: AgentCatalog,
        webhooks: Collection[WebhookDestination],
        senders: SenderDirectory,
        audience: Audience,
        groups: Collection[Group],
        samples: Collection[WorkflowSamples] | None = None,
        tester: StepTester | None = None,
        clock: Clock | None = None,
    ) -> None:
        self._samples = samples
        self._tester = tester
        self._clock = clock
        self._groups = groups
        self._workflows = workflows
        self._runs = runs
        self._runner = runner
        self._checker = checker
        self._users = users
        self._agents = agents
        self._webhooks = webhooks
        self._senders = senders
        self._audience = audience

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/workflows", self._list)
        app.router.add_post("/api/workflows", self._create)
        app.router.add_post("/api/workflows/check", self._check)
        app.router.add_get("/api/workflows/{id}", self._read)
        app.router.add_put("/api/workflows/{id}", self._save)
        app.router.add_delete("/api/workflows/{id}", self._delete)
        app.router.add_post("/api/workflows/{id}/runs", self._start)
        app.router.add_get("/api/workflows/{id}/samples", self._samples_read)
        app.router.add_put("/api/workflows/{id}/samples/inputs", self._samples_inputs)
        app.router.add_post("/api/workflows/{id}/test", self._test)
        app.router.add_get("/api/workflow-runs", self._runs_list)
        app.router.add_get("/api/workflow-runs/{id}", self._run_read)
        app.router.add_post("/api/workflow-runs/{id}/stop", self._stop)
        app.router.add_post("/api/workflow-runs/{id}/restart", self._restart)
        app.router.add_post("/api/workflow-runs/{id}/again", self._again)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        manager = caller.can(Permission.MANAGE_WORKFLOWS)
        last: dict[str, WorkflowRun] = {}
        for run in self._visible_runs(caller):
            if run.parent_run_id is None and (
                run.workflow not in last or run.created_at > last[run.workflow].created_at
            ):
                last[run.workflow] = run
        rows = []
        for workflow in sorted(self._workflows.all(), key=lambda w: w.id):
            available = self._audience.includes(caller.user, workflow.available_to)
            if not (manager or available):
                continue
            recent = last.get(workflow.id)
            rows.append(
                {
                    "id": workflow.id,
                    "description": workflow.description,
                    "enabled": workflow.enabled,
                    "available_to": workflow.available_to,
                    "inputs": workflow.inputs,
                    "steps": sum(1 for _ in workflow.walk()),
                    "may_run": available and workflow.enabled,
                    "last_run": self._summary(recent) if recent else None,
                }
            )
        body: dict[str, Any] = {"workflows": rows, "may_edit": manager}
        if manager:
            body["choices"] = self._choices(caller)
        return web.json_response(body)

    def _choices(self, caller: WebCaller) -> dict[str, Any]:
        """What the editor offers to pick from."""
        admin = caller.can(Permission.ADMINISTER)
        return {
            "agents": [
                {"id": a.id, "description": a.description}
                for a in self._agents.all()
                if a.enabled and (admin or self._audience.includes(caller.user, a.available_to))
            ],
            "webhooks": [
                {"id": w.id, "description": w.description, "fields": w.fields}
                for w in sorted(self._webhooks.all(), key=lambda w: w.id)
            ],
            "workflows": sorted(w.id for w in self._workflows.all()),
            "channels": self._senders.names(),
            "groups": [
                {"id": g.id, "name": g.name}
                for g in sorted(self._groups.all(), key=lambda g: g.name.casefold())
                if admin or g.id in caller.user.group_ids
            ],
        }

    @staticmethod
    def _audiences(caller: WebCaller) -> list[str] | None:
        """What a save may add to `available_to`; None: anything."""
        if caller.can(Permission.ADMINISTER):
            return None
        return [
            EVERYONE,
            *(f"group:{g}" for g in caller.user.group_ids),
            *(f"team:{t}" for t in caller.user.team_ids),
        ]

    async def _read(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        workflow = self._get(request, caller)
        return web.json_response(
            {
                "workflow": workflow.model_dump(mode="json"),
                "yaml": WorkflowYaml.dump(workflow),
                "may_run": workflow.enabled
                and self._audience.includes(caller.user, workflow.available_to),
            }
        )

    async def _check(self, request: web.Request) -> web.Response:
        """A workflow being edited, as the server reads it, and what is wrong with
        it, per step; saves nothing. The editor turns YAML into the object and back
        here."""
        WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        body = await RequestBody.parse(request, WorkflowSaveRequest)
        try:
            data = self._data(body, None)
            workflow = Workflow.model_validate(data)
        except ValidationError as exc:
            issues = WorkflowIssues.of_validation(exc, data)
            return web.json_response(self._issues_body(issues))
        except ValueError as exc:
            return web.json_response(self._issues_body([WorkflowIssue(message=str(exc))]))
        issues = WorkflowIssues.of_problems(self._checker.problems(workflow))
        return web.json_response(
            {
                "workflow": workflow.model_dump(mode="json"),
                "yaml": WorkflowYaml.dump(workflow),
                **self._issues_body(issues),
            }
        )

    @staticmethod
    def _issues_body(issues: list[WorkflowIssue]) -> dict[str, Any]:
        return {
            "issues": [i.model_dump() for i in issues],
            "problems": [f"step {i.step}: {i.message}" if i.step else i.message for i in issues],
        }

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        body = await RequestBody.parse(request, WorkflowSaveRequest)
        workflow = self._valid(body, None)
        if self._workflows.get(workflow.id) is not None:
            raise web.HTTPConflict(text=f"a workflow called {workflow.id} exists")
        self._check_audience(caller, workflow, [])
        self._check_reach(caller, workflow)
        await self._workflows.put(workflow)
        return web.json_response({"id": workflow.id}, status=201)

    async def _save(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        current = self._get(request, caller)
        self._check_reach(caller, current)
        body = await RequestBody.parse(request, WorkflowSaveRequest)
        workflow = self._valid(body, current.id)
        self._check_audience(caller, workflow, current.available_to)
        self._check_reach(caller, workflow)
        await self._workflows.put(workflow)
        return web.json_response({"ok": True})

    async def _delete(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        workflow = self._get(request, caller)
        self._check_reach(caller, workflow)
        await self._workflows.delete(workflow.id)
        if self._samples is not None and self._samples.get(workflow.id) is not None:
            await self._samples.delete(workflow.id)
        return web.json_response({"ok": True})

    async def _samples_read(self, request: web.Request) -> web.Response:
        """Example data to edit with: inputs, and what each step answered, from a
        test of it or from the caller's latest run (whichever is newer)."""
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        name = request.match_info["id"]
        kept = self._own_samples(name, caller)
        steps = {k: v.model_dump(mode="json") for k, v in kept.steps.items()}
        inputs = kept.inputs
        runs = [
            r
            for r in self._visible_runs(caller)
            if r.workflow == name and r.parent_run_id is None and r.user_id == caller.user.id
        ]
        if runs:
            latest = max(runs, key=lambda r: r.created_at)
            for result in latest.steps.values():
                if result.status is not StepStatus.DONE or result.finished_at is None:
                    continue
                known = kept.steps.get(result.step_id)
                if known is None or known.at < result.finished_at:
                    steps[result.step_id] = StepSample(
                        output=result.output, at=result.finished_at, source="run"
                    ).model_dump(mode="json")
            if not inputs:
                inputs = latest.inputs
        return web.json_response({"inputs": inputs, "steps": steps})

    async def _samples_inputs(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        body = await RequestBody.parse(request, WorkflowInputsRequest)
        name = self._sample_name(request)
        kept = self._kept_samples(name)
        await self._store_samples(
            kept.model_copy(update={"inputs": body.inputs, "inputs_user_id": caller.user.id})
        )
        return web.json_response({"ok": True})

    async def _test(self, request: web.Request) -> web.Response:
        """Runs one step on the example data, keeps what it answers as its example,
        and answers it (or why it failed). An agent's turn, a message and a post
        happen for real."""
        caller = WebAuth.caller(request, Permission.MANAGE_WORKFLOWS)
        body = await RequestBody.parse(request, WorkflowTestRequest)
        if self._tester is None or self._clock is None:
            raise web.HTTPNotImplemented(text="testing steps is not available here")
        name = self._sample_name(request)
        kept = self._own_samples(name, caller)
        try:
            output = await self._tester.test(
                {**body.workflow, "id": name}, body.step, caller.user, kept
            )
        except (StepFailedError, RunDeclinedError, TurnFailedError) as exc:
            return web.json_response({"ok": False, "error": str(exc)})
        sample = StepSample(
            output=output, at=self._clock.now(), source="test", user_id=caller.user.id
        )
        latest = self._kept_samples(name)
        await self._store_samples(
            latest.model_copy(update={"steps": {**latest.steps, body.step: sample}})
        )
        return web.json_response({"ok": True, "output": output})

    @staticmethod
    def _sample_name(request: web.Request) -> str:
        name = request.match_info["id"]
        if not NAME.match(name):
            raise web.HTTPBadRequest(text="give the workflow a name first (Settings)")
        return name

    def _kept_samples(self, name: str) -> WorkflowSamples:
        kept = self._samples.get(name) if self._samples is not None else None
        return kept or WorkflowSamples(id=name)

    def _own_samples(self, name: str, caller: WebCaller) -> WorkflowSamples:
        """The example data the caller put there: a test runs with its tester's
        rights, so what it answered is theirs."""
        kept = self._kept_samples(name)
        mine = caller.user.id
        return WorkflowSamples(
            id=name,
            inputs=kept.inputs if kept.inputs_user_id == mine else {},
            inputs_user_id=mine,
            steps={k: v for k, v in kept.steps.items() if v.user_id == mine},
        )

    async def _store_samples(self, samples: WorkflowSamples) -> None:
        if self._samples is not None:
            await self._samples.put(samples)

    async def _start(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        workflow = self._get(request, caller)
        body = await RequestBody.parse(request, WorkflowRunRequest)
        try:
            run = await self._runner.start(workflow.id, caller.user, body.inputs, "console")
        except WorkflowStartError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response({"run": self._summary(run)}, status=201)

    async def _runs_list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        name = request.query.get("workflow")
        rows = [
            r
            for r in self._visible_runs(caller)
            if r.parent_run_id is None and (name is None or r.workflow == name)
        ]
        rows.sort(key=lambda r: r.created_at, reverse=True)
        return web.json_response({"runs": [self._summary(r) for r in rows[:RUN_LIST_LIMIT]]})

    async def _run_read(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        run = self._run(request, caller)
        called = self._runs.filter(lambda r: r.parent_run_id == run.id)
        return web.json_response(
            {
                "run": {
                    **run.model_dump(mode="json", exclude={"binding"}),
                    "user": self._name(run.user_id),
                    "active": self._runner.running(run.id),
                    "mine": run.user_id == caller.user.id,
                },
                "called": [self._summary(r) for r in called],
            }
        )

    async def _stop(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        run = self._run(request, caller)
        if not await self._runner.cancel(run.id):
            raise web.HTTPConflict(text="the run is not going")
        return web.json_response({"ok": True})

    async def _restart(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        run = self._run(request, caller)
        self._check_runner(caller, run)
        body = await RequestBody.parse(request, WorkflowRestartRequest)
        try:
            await self._runner.restart(run.id, body.from_step)
        except WorkflowStartError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response({"ok": True})

    async def _again(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        run = self._run(request, caller)
        self._check_runner(caller, run)
        try:
            again = await self._runner.start(run.workflow, caller.user, run.inputs, "console")
        except WorkflowStartError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        return web.json_response({"run": self._summary(again)}, status=201)

    @staticmethod
    def _check_runner(caller: WebCaller, run: WorkflowRun) -> None:
        """A run acts as its user: only they start it again."""
        if run.user_id != caller.user.id:
            raise web.HTTPForbidden(text="only the user a run is for starts it again")

    def _parse(self, body: WorkflowSaveRequest, workflow_id: str | None) -> Workflow:
        data = self._data(body, workflow_id)
        try:
            return Workflow.model_validate(data)
        except ValidationError as exc:
            issues = WorkflowIssues.of_validation(exc, data)
            raise ValueError(
                "; ".join(f"step {i.step}: {i.message}" if i.step else i.message for i in issues)
            ) from exc

    def _data(self, body: WorkflowSaveRequest, workflow_id: str | None) -> dict[str, Any]:
        """The document as given, named; checked only for its name."""
        if (body.workflow is None) == (body.yaml is None):
            raise ValueError("give either `workflow` or `yaml`")
        if body.workflow is not None:
            data = dict(body.workflow)
            if workflow_id is not None:
                data["id"] = workflow_id
        else:
            name = workflow_id or "draft"
            data = WorkflowYaml.load(body.yaml or "", name)
        name = str(data.get("id", ""))
        if not NAME.match(name):
            raise ValueError("the name: lower-case letters, digits, - and _, up to 64")
        return data

    def _valid(self, body: WorkflowSaveRequest, workflow_id: str | None) -> Workflow:
        try:
            workflow = self._parse(body, workflow_id)
        except ValueError as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc
        problems = self._checker.problems(workflow)
        if problems:
            raise web.HTTPBadRequest(text="; ".join(problems))
        return workflow

    def _check_audience(self, caller: WebCaller, workflow: Workflow, before: list[str]) -> None:
        allowed = self._audiences(caller)
        if allowed is None:
            return
        added = [a for a in workflow.available_to if a not in before and a not in allowed]
        if added:
            raise web.HTTPForbidden(
                text=f"only an administrator makes a workflow available to {', '.join(added)}"
            )

    def _check_reach(self, caller: WebCaller, workflow: Workflow) -> None:
        """Without `administer`: the workflow, its agents and the workflows it
        starts are all available to the caller."""
        if caller.can(Permission.ADMINISTER):
            return
        out: list[str] = []
        if not self._audience.includes(caller.user, workflow.available_to):
            out.append(f"the workflow {workflow.id}")
        for step in workflow.walk():
            if step.kind is StepKind.AGENT:
                agent = self._agents.get(step.agent or "")
                if agent is None or not (
                    agent.id == AgentCatalog.ORCHESTRATOR  # everyone's
                    or self._audience.includes(caller.user, agent.available_to)
                ):
                    out.append(f"the agent {step.agent}")
            elif step.kind is StepKind.WORKFLOW and step.workflow != workflow.id:
                other = self._workflows.get(step.workflow or "")
                if other is None or not self._audience.includes(caller.user, other.available_to):
                    out.append(f"the workflow {step.workflow}")
        if out:
            raise web.HTTPForbidden(
                text=f"not available to you: {', '.join(dict.fromkeys(out))}; "
                "only an administrator changes this workflow"
            )

    def _get(self, request: web.Request, caller: WebCaller) -> Workflow:
        workflow = self._workflows.get(request.match_info["id"])
        if workflow is None or not (
            caller.can(Permission.MANAGE_WORKFLOWS)
            or self._audience.includes(caller.user, workflow.available_to)
        ):
            raise web.HTTPNotFound(text="no such workflow")
        return workflow

    def _visible_runs(self, caller: WebCaller) -> list[WorkflowRun]:
        if caller.can(Permission.ADMINISTER):
            return self._runs.all()
        return self._runs.filter(lambda r: r.user_id == caller.user.id)

    def _run(self, request: web.Request, caller: WebCaller) -> WorkflowRun:
        run = self._runs.get(request.match_info["id"])
        if run is None or not (run.user_id == caller.user.id or caller.can(Permission.ADMINISTER)):
            raise web.HTTPNotFound(text="no such run")
        return run

    def _summary(self, run: WorkflowRun) -> dict[str, Any]:
        return {
            "id": run.id,
            "workflow": run.workflow,
            "status": run.status,
            "user_id": run.user_id,
            "user": self._name(run.user_id),
            "started_by": run.started_by,
            "created_at": run.created_at.isoformat(),
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "error": run.error,
            "steps": len(run.steps),
        }

    def _name(self, user_id: str) -> str:
        user = self._users.get(user_id)
        return user.name if user else user_id
