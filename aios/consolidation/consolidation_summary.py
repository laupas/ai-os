from aios.conversations.thread_opener import ThreadOpener
from aios.entities.memories.consolidation_action import ConsolidationAction
from aios.entities.memories.consolidation_change import ConsolidationChange
from aios.entities.memories.consolidation_pass import ConsolidationPass
from aios.entities.memories.consolidation_scope import ConsolidationScope
from aios.entities.memories.consolidation_status import ConsolidationStatus
from aios.entities.users.user import User

MAX_LINES = 10
VERBS = {
    ConsolidationAction.ADD: "Remember",
    ConsolidationAction.MERGE: "Merge",
    ConsolidationAction.REMOVE: "Forget",
}


class ConsolidationSummary:
    """Tells a user what their pass proposes that waits for them, one line each, with
    the place in the console to confirm it. Sent where they get runs (`Reach.runs`);
    nothing is sent when nothing waits for them."""

    def __init__(self, threads: ThreadOpener, public_url: str | None = None) -> None:
        self._threads = threads
        self._public_url = (public_url or "").rstrip("/")

    async def send(self, user: User, run: ConsolidationPass) -> None:
        text = self.text(run)
        if text is not None:
            await self._threads.open(user, text)

    def text(self, run: ConsolidationPass) -> str | None:
        mine = [c for c in run.changes if c.status is ConsolidationStatus.PENDING]
        own = [c for c in mine if c.scope is ConsolidationScope.OWN]
        if not own:
            return None
        lines = [
            f"I went through your recent conversations and propose {len(own)} "
            f"change{'s' if len(own) != 1 else ''} to what I remember about you:"
        ]
        lines += [f"- {self._line(c)}" for c in own[:MAX_LINES]]
        if len(own) > MAX_LINES:
            lines.append(f"- and {len(own) - MAX_LINES} more")
        shared = len(mine) - len(own)
        if shared:
            lines.append(
                f"{shared} more touch{'es' if shared == 1 else ''} shared memories and "
                "wait for an approver."
            )
        where = "Memories → Consolidation in the console"
        if self._public_url:
            where += f": {self._public_url}/#/memories?review={run.id}"
        lines.append(f"Nothing changes until you confirm them under {where}.")
        return "\n".join(lines)

    @staticmethod
    def _line(change: ConsolidationChange) -> str:
        verb = VERBS[change.action]
        about = f"{change.subject}: " if change.subject else ""
        if change.action is ConsolidationAction.REMOVE:
            return f"{verb} {about}{change.reason or 'outdated'}".rstrip(": ")
        return f"{verb} {about}{change.text or ''}"[:200]
