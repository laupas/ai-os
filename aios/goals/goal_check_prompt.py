from aios.common.data_fence import DataFence
from aios.entities.goals.goal import Goal

RECENT_LOG = 15


class GoalCheckPrompt:
    """The checklist of a goal's follow-up: a quiet trigger run's prompt.

    What the goal says (its title, what done means, the log) was written by people
    and agents, and may quote a mail; it goes in fenced as data (`DataFence`), so the
    agent uses it without taking orders from it.
    """

    def build(self, goal: Goal, owner: str) -> str:
        assert goal.waiting_on is not None
        facts = [
            f"Goal: {goal.title}",
            f"Belongs to: {owner}",
            f"Done when: {goal.done_when or '(not said)'}",
            f"Due: {goal.due_on.isoformat() if goal.due_on else '(no date)'}",
            f"Waiting on: {goal.waiting_on.on}",
            f"Expected by: {goal.waiting_on.expected_at.isoformat()}",
            "Next steps: " + ("; ".join(goal.next_steps) or "(none)"),
            "Recent log:",
            *[f"- {e.at.isoformat()} {e.kind.value}: {e.text}" for e in goal.log[-RECENT_LOG:]],
        ]
        return (
            f"## Follow-up of goal {goal.id}\n"
            "What this goal waits for was expected by now. Check, with the tools you "
            "have (mail, calendar, messages, the earlier conversations), whether it "
            "happened or anything else moved the goal on, and go on with it as far as "
            "you can. If you have the skill `goals`, follow it.\n\n"
            "- If it happened, do the next step you can take yourself (with the usual "
            "approvals); if it is late, chase it when that is a step you may take.\n"
            "- If something needs the user (a decision, a reply to approve, a date to "
            "confirm, it is done), report it, with what you suggest as the next step.\n"
            "- If you have the tool `goal_update`, record what you found or did on the "
            f"goal (id `{goal.id}`): a note, new next steps, a new expected date, or "
            "the state.\n"
            "- If nothing changed and nothing needs the user, there is nothing to "
            "report.\n\n" + DataFence.wrap("\n".join(facts), "The goal as recorded so far.")
        )
