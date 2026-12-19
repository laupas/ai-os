from datetime import UTC, datetime
from typing import Any

from aios.common.clock import Clock
from aios.entities.goals.goal import Goal
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.entities.workflows.workflow_run import WorkflowRun
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_actor import GoalActor
from aios.goals.goal_book import GoalBook
from aios.goals.goal_draft import GoalDraft
from aios.goals.goal_links import GoalLinks
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.tools.message_recipients import MessageRecipients
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.users.default_groups import DefaultGroups
from tests.fakes.set_clock import SetClock
from tests.fakes.world import World

NOW = datetime(2026, 12, 19, 9, 0, tzinfo=UTC)


class GoalBench:
    """Goals over a `World`: Alice (administrator), Bob (no group), Carol (member,
    in the team `home` with Bob) and Dora (a trusted contact). The clock stands still
    at `NOW` until moved."""

    def __init__(self, world: World | None = None, clock: Clock | None = None) -> None:
        self.world = world or World()
        self.clock = clock or SetClock(NOW)
        store = self.world.store
        self.goals: Collection[Goal] = Collection(
            CollectionDefinition(name="goals", entity=Goal), store
        )
        self.workflow_runs: Collection[WorkflowRun] = Collection(
            CollectionDefinition(name="workflow-runs", entity=WorkflowRun), store
        )
        self.trigger_runs: Collection[TriggerRun] = Collection(
            CollectionDefinition(name="trigger-runs", entity=TriggerRun), store
        )
        self.links = GoalLinks(self.world.conversations, self.workflow_runs)
        self.book = GoalBook(
            self.goals, self.clock, self.world.ids, self.links, self.world.resolver
        )
        self.access = GoalAccess(self.world.authorizer)
        self.owners = GoalOwnerCheck(
            MessageRecipients(self.world.users, self.world.teams),
            self.world.authorizer,
            self.world.users,
        )
        self.run_log = TriggerRunLog(self.trigger_runs, self.clock, self.world.ids)
        self.carol = User(id="carol", name="Carol", group_ids=[DefaultGroups.MEMBER])
        self.dora = User(id="dora", name="Dora", group_ids=["trusted_contact"])

    async def setup(self) -> "GoalBench":
        await self.world.setup()
        await self.world.teams.put(Team(id="home", name="Home"))
        self.carol = self.carol.model_copy(update={"team_ids": ["home"]})
        await self.world.users.put(self.carol)
        await self.world.users.put(self.dora)
        bob = self.world.bob.model_copy(update={"team_ids": ["home"]})
        await self.world.users.put(bob)
        self.world.bob = bob
        return self

    async def goal(self, owner: str = "", by: str = "alice", **fields: Any) -> Goal:
        """A goal made by `by` for `owner` (empty: themselves), as a person would."""
        user = self.world.users.get(by)
        assert user is not None
        draft = GoalDraft.model_validate({"title": "Find a plumber", **fields})
        decision = self.owners.decide(user, owner)
        return await self.book.create(draft, decision, by, GoalActor(author=by))
