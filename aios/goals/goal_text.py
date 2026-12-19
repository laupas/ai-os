from aios.entities.goals.goal import Goal
from aios.entities.triggers.trigger_run import TriggerRun
from aios.entities.users.team import Team
from aios.entities.users.user import User
from aios.storage.collection import Collection


class GoalText:
    """A goal in words, for an agent (`goal_list`, `goal_get`)."""

    def __init__(self, users: Collection[User], teams: Collection[Team] | None = None) -> None:
        self._users = users
        self._teams = teams

    def owner(self, goal: Goal) -> str:
        if goal.owner_user_id is not None:
            user = self._users.get(goal.owner_user_id)
            return user.name if user is not None else goal.owner_user_id
        team = self._teams.get(goal.owner_team_id) if self._teams is not None else None
        return f"team {team.name if team is not None else goal.owner_team_id}"

    def line(self, goal: Goal) -> str:
        parts = [f"{goal.id}: {goal.title} [{goal.state.value}]", f"owner {self.owner(goal)}"]
        if goal.due_on is not None:
            parts.append(f"due {goal.due_on.isoformat()}")
        if goal.waiting_on is not None:
            parts.append(f"waiting on {goal.waiting_on.on}")
        if goal.next_steps:
            parts.append(f"next: {goal.next_steps[0]}")
        return ", ".join(parts)

    def full(self, goal: Goal, runs: list[TriggerRun], log_lines: int = 20) -> str:
        lines = [
            f"Goal {goal.id}: {goal.title}",
            f"State: {goal.state.value}",
            f"Owner: {self.owner(goal)}",
            f"Done when: {goal.done_when or '(not said)'}",
            f"Due: {goal.due_on.isoformat() if goal.due_on else '(no date)'}",
            f"Agent: {goal.agent or '(orchestrator)'}",
            "Next steps: " + ("; ".join(goal.next_steps) or "(none)"),
        ]
        if goal.waiting_on is not None:
            lines.append(
                f"Waiting on: {goal.waiting_on.on}, expected "
                f"{goal.waiting_on.expected_at.isoformat()}"
            )
        if goal.next_check_at is not None:
            lines.append(f"Next follow-up: {goal.next_check_at.isoformat()}")
        lines.append("Log (newest last):")
        for entry in goal.log[-log_lines:]:
            where = f" (conversation {entry.conversation_id})" if entry.conversation_id else ""
            lines.append(f"- {entry.at.isoformat()} {entry.kind.value}: {entry.text}{where}")
        if runs:
            lines.append("Follow-up checks (newest first):")
            for run in runs[:5]:
                outcome = run.outcome.value if run.outcome is not None else "running"
                said = f": {run.summary or run.error}" if (run.summary or run.error) else ""
                lines.append(f"- {run.started_at.isoformat()} {outcome}{said}")
        return "\n".join(lines)
