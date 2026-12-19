from aios.steering.steer import Steer


class SteeringInbox:
    """Messages sent during a turn, until that turn takes them or they become a turn
    of their own.

    A turn started by a person's message is open for steering while it runs, and
    only for that person: a message from anyone else in the conversation follows the
    ordinary way (its own turn, with its sender's rights). An offered message is
    either taken by a turn, between two tool calls, or withdrawn by its own waiting
    turn once it holds the conversation; both happen without an await in between,
    so a message is used exactly once.

    A message not taken when its turn ends stays here until it is withdrawn; a next
    turn of the same user may take it before that.
    """

    def __init__(self) -> None:
        self._open: dict[str, str] = {}
        self._pending: dict[str, list[Steer]] = {}
        self._handed: dict[str, list[tuple[str, list[Steer]]]] = {}

    def open(self, conversation_id: str, user_id: str) -> None:
        self._open[conversation_id] = user_id

    def close(self, conversation_id: str) -> None:
        self._open.pop(conversation_id, None)
        self._handed.pop(conversation_id, None)

    def offer(self, steer: Steer) -> bool:
        """Keeps the message for the running turn, if one is open to its sender."""
        if self._open.get(steer.conversation_id) != steer.user_id:
            return False
        self._pending.setdefault(steer.conversation_id, []).append(steer)
        return True

    def take(self, conversation_id: str, user_id: str, by: str | None = None) -> list[Steer]:
        """The user's waiting messages, in the order they came, now the turn's.
        `by` names the agent that took them when it is not the turn's main one, so
        the main one is told when that agent hands back (`handed_on`)."""
        waiting = self._pending.get(conversation_id, [])
        taken = [s for s in waiting if s.user_id == user_id]
        if not taken:
            return []
        rest = [s for s in waiting if s.user_id != user_id]
        if rest:
            self._pending[conversation_id] = rest
        else:
            self._pending.pop(conversation_id, None)
        if by is not None:
            self._handed.setdefault(conversation_id, []).append((by, taken))
        return taken

    def handed_on(self, conversation_id: str) -> list[tuple[str, list[Steer]]]:
        """The messages other agents of the turn took since last asked, with who
        took them."""
        return self._handed.pop(conversation_id, [])

    def withdraw(self, steer: Steer) -> bool:
        """Takes the message back for a turn of its own; False if a turn has it."""
        waiting = self._pending.get(steer.conversation_id, [])
        if not any(s.id == steer.id for s in waiting):
            return False
        rest = [s for s in waiting if s.id != steer.id]
        if rest:
            self._pending[steer.conversation_id] = rest
        else:
            self._pending.pop(steer.conversation_id, None)
        return True
