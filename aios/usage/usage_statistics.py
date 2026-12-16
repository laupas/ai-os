from collections.abc import Callable
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from aios.agents.agent_grant_rule import DELEGATE_TOOLS
from aios.entities.conversations.conversation import Conversation
from aios.entities.memories.memory import Memory
from aios.entities.triggers.trigger import Trigger
from aios.entities.usage.turn_usage import TurnUsage
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.triggers.trigger_finder import TriggerFinder
from aios.usage.day_usage import DayUsage
from aios.usage.trigger_usage import TriggerUsage
from aios.usage.usage_log import UsageLog
from aios.usage.usage_report import UsageReport
from aios.usage.user_usage import UserUsage
from aios.usage.workflow_usage import WorkflowUsage


class UsageStatistics:
    """Adds up the recorded turns of a period per user, day, agent, connector,
    model and trigger, next to what users have now (conversations, triggers,
    memories). Days are counted in ai-os's time zone."""

    def __init__(
        self,
        usage: UsageLog,
        users: Collection[User],
        conversations: Collection[Conversation],
        triggers: Collection[Trigger],
        memories: Collection[Memory],
        timezone: Callable[[], str],
    ) -> None:
        self._usage = usage
        self._users = users
        self._conversations = conversations
        self._triggers = triggers
        self._finder = TriggerFinder(triggers)
        self._memories = memories
        self._timezone = timezone

    async def report(self, start: date, end: date, user_ids: set[str] | None = None) -> UsageReport:
        """`user_ids`: only these users; None is everyone, deleted users included."""
        zone = ZoneInfo(self._timezone())
        wanted = (lambda _: True) if user_ids is None else (lambda uid: uid in user_ids)
        turns = [
            t
            for t in await self._usage.read(start, end)
            if wanted(t.user_id) and start <= self._day(t.at, zone) <= end
        ]
        report = UsageReport(start=start, end=end)
        people: dict[str, UserUsage] = {}
        for user in self._users.all():
            if wanted(user.id):
                people[user.id] = UserUsage(user_id=user.id, name=user.name)
        days = {
            start + timedelta(days=i): DayUsage(day=start + timedelta(days=i))
            for i in range((end - start).days + 1)
        }
        triggers: dict[str, TriggerUsage] = {}
        workflows: dict[tuple[str, str], WorkflowUsage] = {}
        for turn in turns:
            person = people.setdefault(
                turn.user_id, UserUsage(user_id=turn.user_id, name=turn.user_id)
            )
            self._add(report, person, days[self._day(turn.at, zone)], triggers, turn)
            if turn.workflow is not None:
                key = (turn.workflow, turn.user_id)
                workflows.setdefault(
                    key, WorkflowUsage(workflow=turn.workflow, user_id=turn.user_id)
                ).totals.add(turn)
        self._add_holdings(people, start, end, zone)
        report.users = sorted(people.values(), key=lambda u: (-u.totals.cost_usd, u.name.lower()))
        report.days = list(days.values())
        report.triggers = sorted(triggers.values(), key=lambda t: -t.totals.cost_usd)
        report.workflows = sorted(workflows.values(), key=lambda w: -w.totals.cost_usd)
        return report

    def _add(
        self,
        report: UsageReport,
        person: UserUsage,
        day: DayUsage,
        triggers: dict[str, TriggerUsage],
        turn: TurnUsage,
    ) -> None:
        report.totals.add(turn)
        report.estimated = report.estimated or turn.estimated
        person.totals.add(turn)
        uid = turn.user_id
        self._count(person.channels, turn.channel, 1)
        self._count(report.channels, turn.channel, 1)
        if person.last_active is None or turn.at > person.last_active:
            person.last_active = turn.at
        if turn.trigger_id is not None:
            person.triggered.add(turn)
            # Recorded under the id the trigger had then: a renamed one counts as itself.
            # A mark that is no trigger file (a memory consolidation pass, a trigger
            # deleted since) runs for many users: one row each, not one for all.
            trigger = self._finder.find(turn.trigger_id)
            name = trigger.id if trigger else turn.trigger_id
            key = name if trigger else f"{name}\n{uid}"
            if key not in triggers:
                triggers[key] = TriggerUsage(trigger_id=name, name=name, user_id=uid)
            triggers[key].totals.add(turn)
        self._count(day.turns, uid, 1)
        if turn.queued_seconds >= 1:
            day.queued_turns += 1
            day.queued_seconds_total += turn.queued_seconds
            day.queued_seconds_max = max(day.queued_seconds_max, turn.queued_seconds)
        metrics = turn.metrics
        if metrics is None:
            return
        self._count(day.cost_usd, uid, metrics.total_usd)
        self._count(day.tokens, uid, metrics.tokens.total)
        for agent, tokens in metrics.agents.items():
            self._count(person.agents, agent, tokens.total)
            self._count(report.agents, agent, tokens.total)
        for model, cost in metrics.models.items():
            self._count(person.models, model, cost)
            self._count(report.models, model, cost)
        for service, cost in metrics.services.items():
            self._count(report.services, service, cost)
        for tool, calls in metrics.tools.items():
            if tool in DELEGATE_TOOLS:
                continue
            connector = self._connector(tool)
            self._count(person.connectors, connector, calls)
            self._count(report.connectors, connector, calls)

    def _add_holdings(
        self, people: dict[str, UserUsage], start: date, end: date, zone: ZoneInfo
    ) -> None:
        for conversation in self._conversations.filter(lambda c: not c.hidden):
            for uid in conversation.participants:
                person = people.get(uid)
                if person is None:
                    continue
                person.conversations_total += 1
                if start <= self._day(conversation.created_at, zone) <= end:
                    person.conversations_new += 1
                if start <= self._day(conversation.updated_at, zone) <= end:
                    person.conversations_active += 1
        for trigger in self._triggers.all():
            person = people.get(trigger.user_id)
            if person is not None:
                person.triggers += 1
                person.triggers_enabled += int(trigger.enabled)
        for memory in self._memories.all():
            person = people.get(memory.user_id) if memory.user_id else None
            if person is not None:
                person.memories += 1

    @staticmethod
    def _connector(tool: str) -> str:
        """`mcp__outlook__send_mail` is the outlook connector; a built-in tool stands for itself."""
        parts = tool.split("__")
        return parts[1] if len(parts) >= 3 and parts[0] == "mcp" else tool

    @staticmethod
    def _count(counts: dict, key: str, amount: float) -> None:  # type: ignore[type-arg]
        counts[key] = counts.get(key, 0) + amount

    @staticmethod
    def _day(moment: datetime, zone: ZoneInfo) -> date:
        return moment.astimezone(zone).date()
