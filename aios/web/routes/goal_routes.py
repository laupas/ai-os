from typing import Any

from aiohttp import web

from aios.entities.agents.agent import Agent
from aios.entities.conversations.conversation import Conversation
from aios.entities.goals.goal import Goal
from aios.entities.users.permission import Permission
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_book import GoalBook
from aios.goals.goal_change import GoalChange
from aios.goals.goal_draft import GoalDraft
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.goals.goal_owner_decision import GoalOwnerDecision
from aios.goals.goal_owner_verdict import GoalOwnerVerdict
from aios.storage.collection import Collection
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.web.goal_create_request import GoalCreateRequest
from aios.web.goal_note_request import GoalNoteRequest
from aios.web.request_body import RequestBody
from aios.web.web_auth import WebAuth
from aios.web.web_caller import WebCaller
from aios.web.web_routes import WebRoutes


class GoalRoutes(WebRoutes):
    """The Goals page: the board, a goal with its log, and changing it.

    Everyone who may chat sees and changes their own goals, their teams' and those
    they made; `view_goals` sees everyone's and `manage_goals` changes everyone's
    (`GoalAccess`). A goal for somebody else follows the rights of messaging them
    (`GoalOwnerCheck`): free for people who may be messaged unasked, and otherwise
    only for `manage_goals`, or for an approver (`approve`) when everyone it reaches
    shares a team with them, since nobody else would be asked here. Every change
    goes through `GoalBook`, with a log line, and into the audit trail.
    """

    def __init__(
        self,
        goals: Collection[Goal],
        book: GoalBook,
        access: GoalAccess,
        owners: GoalOwnerCheck,
        runs: TriggerRunLog,
        users: Collection[User],
        conversations: Collection[Conversation],
        agents: Collection[Agent],
        teams: Collection[Team] | None = None,
    ) -> None:
        self._goals = goals
        self._book = book
        self._access = access
        self._owners = owners
        self._runs = runs
        self._users = users
        self._conversations = conversations
        self._agents = agents
        self._teams = teams

    def register(self, app: web.Application) -> None:
        app.router.add_get("/api/goals", self._list)
        app.router.add_post("/api/goals", self._create)
        app.router.add_get("/api/goals/{id}", self._read)
        app.router.add_patch("/api/goals/{id}", self._change)
        app.router.add_post("/api/goals/{id}/log", self._note)

    async def _list(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        seen = [g for g in self._goals.all() if self._access.sees(caller, g)]
        query = request.query
        if query.get("ended") not in ("1", "true"):
            seen = [g for g in seen if not g.state.ended]
        for key, field in (
            ("owner", "owner_user_id"),
            ("team", "owner_team_id"),
            ("agent", "agent"),
            ("state", "state"),
        ):
            if query.get(key):
                seen = [g for g in seen if str(getattr(g, field) or "") == query[key]]
        seen.sort(key=lambda g: g.updated_at, reverse=True)
        return web.json_response(
            {
                "goals": [self._summary(caller, g) for g in seen],
                "owners": self._owner_choices(caller),
            }
        )

    async def _read(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        goal = self._visible(caller, request)
        conversations = sorted(
            (
                c
                for c in self._conversations.filter(lambda c: c.goal_id == goal.id)
                if not c.hidden
                and (caller.can(Permission.ADMINISTER) or c.readable_by(caller.user))
            ),
            key=lambda c: c.updated_at,
            reverse=True,
        )
        return web.json_response(
            {
                **self._summary(caller, goal),
                "log": [
                    {**e.model_dump(mode="json"), "author_name": self._user_name(e.author)}
                    for e in reversed(goal.log)
                ],
                "runs": [
                    r.model_dump(mode="json") for r in self._runs.of(goal.check_trigger_id, 50)
                ],
                "conversations": [
                    {"id": c.id, "title": c.title, "updated_at": c.updated_at.isoformat()}
                    for c in conversations
                ],
            }
        )

    async def _create(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        body = await RequestBody.parse(request, GoalCreateRequest)
        self._check_agent(body.agent)
        owner = self._owners.decide(caller.user, body.owner)
        if owner.verdict is GoalOwnerVerdict.REFUSED:
            raise web.HTTPBadRequest(text=owner.reason)
        if owner.verdict is GoalOwnerVerdict.ASK and not self._may_decide(caller, owner):
            raise web.HTTPForbidden(
                text=f"a goal for {owner.label} needs an approver, as a message to them would"
            )
        draft = GoalDraft.model_validate(body.model_dump(exclude={"owner"}, exclude_unset=True))
        goal = await self._book.create(draft, owner, caller.user.id, self._actor(caller))
        return web.json_response(self._summary(caller, goal), status=201)

    async def _change(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        goal = self._changeable(caller, request)
        change = await RequestBody.parse(request, GoalChange)
        if change.given("agent"):
            self._check_agent(change.agent)
        updated = await self._book.change(goal.id, change, self._actor(caller))
        if updated is None:
            raise web.HTTPNotFound(text="no such goal")
        return web.json_response(self._summary(caller, updated))

    async def _note(self, request: web.Request) -> web.Response:
        caller = WebAuth.caller(request)
        goal = self._changeable(caller, request)
        body = await RequestBody.parse(request, GoalNoteRequest)
        updated = await self._book.change(goal.id, GoalChange(note=body.text), self._actor(caller))
        if updated is None:
            raise web.HTTPNotFound(text="no such goal")
        return web.json_response(self._summary(caller, updated), status=201)

    def _visible(self, caller: WebCaller, request: web.Request) -> Goal:
        goal = self._goals.get(request.match_info["id"])
        if goal is None or not self._access.sees(caller, goal):
            raise web.HTTPNotFound(text="no such goal")
        return goal

    def _changeable(self, caller: WebCaller, request: web.Request) -> Goal:
        goal = self._visible(caller, request)
        if not self._access.changes(caller, goal):
            raise web.HTTPForbidden(text="only its owner, its team or manage_goals change it")
        return goal

    def _may_decide(self, caller: WebCaller, owner: GoalOwnerDecision) -> bool:
        """Whether the caller may give a goal that would be asked (`ASK`) without
        anyone being asked: `manage_goals` for anyone, `approve` only when every
        person it reaches shares a team with them, as `approve` answers only its
        teams' questions. Nobody else would be asked here."""
        if caller.can(Permission.MANAGE_GOALS):
            return True
        if not caller.can(Permission.APPROVE):
            return False
        if owner.owner_user_id is not None:
            reached = [u for u in [self._users.get(owner.owner_user_id)] if u is not None]
        else:
            reached = self._users.filter(lambda u: owner.owner_team_id in u.team_ids)
        mine = set(caller.user.team_ids)
        return all(u.id == caller.user.id or mine & set(u.team_ids) for u in reached)

    def _check_agent(self, agent: str | None) -> None:
        if agent and self._agents.get(agent) is None:
            raise web.HTTPBadRequest(text=f"there is no agent {agent}")

    @staticmethod
    def _actor(caller: WebCaller) -> GoalActor:
        return GoalActor(author=caller.user.id)

    def _summary(self, caller: WebCaller, goal: Goal) -> dict[str, Any]:
        return {
            **goal.model_dump(mode="json", exclude={"log"}),
            "owner_name": self._owner_name(goal),
            "created_by_name": self._user_name(goal.created_by),
            "may_change": self._access.changes(caller, goal),
            "last_log": goal.log[-1].model_dump(mode="json") if goal.log else None,
        }

    def _owner_name(self, goal: Goal) -> str:
        if goal.owner_user_id is not None:
            return self._user_name(goal.owner_user_id)
        team = self._teams.get(goal.owner_team_id) if self._teams is not None else None
        return team.name if team is not None else str(goal.owner_team_id)

    def _user_name(self, user_id: str) -> str:
        user = self._users.get(user_id)
        return user.name if user is not None else user_id

    def _owner_choices(self, caller: WebCaller) -> list[dict[str, str]]:
        """Whom the picker offers a new goal to: the caller, their teams, and, for an
        approver, the people they share a team with; `manage_goals`, which sees and
        changes everyone's goals anyway, every team and user. Nobody else is listed,
        so a member does not learn who else is in the workspace from here."""
        wide = caller.can(Permission.MANAGE_GOALS)
        mine = set(caller.user.team_ids)
        teams = self._teams.all() if self._teams is not None else []
        choices = [{"key": "", "label": caller.user.name, "kind": "me"}]
        choices += [
            {"key": f"team:{t.id}", "label": t.name, "kind": "team"}
            for t in sorted(teams, key=lambda t: t.name.casefold())
            if wide or t.id in mine
        ]
        if wide or caller.can(Permission.APPROVE):
            choices += [
                {"key": f"user:{u.id}", "label": u.name, "kind": "user"}
                for u in sorted(self._users.all(), key=lambda u: u.name.casefold())
                if u.id != caller.user.id and (wide or mine & set(u.team_ids))
            ]
        return choices
