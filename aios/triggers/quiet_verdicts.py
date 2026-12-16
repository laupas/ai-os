class QuietVerdicts:
    """Hands a quiet trigger run's verdict from `nothing_to_report` to the run that
    waits for it, by conversation: the run says it `expect`s one, the tool
    `record`s it, the run `take`s it when the turn is over. Only a conversation
    that is expected takes a verdict, so the tool does nothing anywhere else.

    In memory: a run lives in one process, and a restart ends it anyway."""

    def __init__(self) -> None:
        self._expected: dict[str, str | None] = {}

    def expect(self, conversation_id: str) -> None:
        self._expected[conversation_id] = None

    def expects(self, conversation_id: str) -> bool:
        return conversation_id in self._expected

    def record(self, conversation_id: str, summary: str) -> bool:
        """False when no quiet run waits in that conversation."""
        if conversation_id not in self._expected:
            return False
        self._expected[conversation_id] = summary.strip() or "Nothing to report."
        return True

    def take(self, conversation_id: str) -> str | None:
        """The summary `nothing_to_report` gave, or None when it was not called."""
        return self._expected.pop(conversation_id, None)
