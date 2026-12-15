from pydantic import BaseModel, Field

from aios.entities.users.reach_kind import ReachKind

WEB = "web"


class Reach(BaseModel):
    """Where ai-os reaches a user with what they did not start, by kind.

    `runs`, `questions` and `system` list chat channels (`slack`, `teams`, ...) a
    conversation is opened on. The web console is always one of them: it keeps every
    conversation and asks for no attention. None: every channel the user has an
    account on; empty: the console only. If none of the chosen channels can reach
    them, every one is used, so nothing is lost.

    `messages` is different: a message (`send_message`) goes out on one way only.
    It names that way (`signal`, `mail`, ...), used when the sender does not ask
    for one; None: the first that reaches them."""

    runs: list[str] | None = Field(default=None, max_length=16)
    """A trigger's run, and an agent that another agent started."""
    questions: list[str] | None = Field(default=None, max_length=16)
    """A workflow run that needs an answer from them, or that failed."""
    system: list[str] | None = Field(default=None, max_length=16)
    """ai-os's own notices to owners: started, updates, unsaved configuration."""
    messages: list[str] | None = Field(default=None, max_length=1)
    """The way a message to them goes out when its sender names none."""

    def choice(self, kind: ReachKind) -> list[str] | None:
        return getattr(self, kind.value)

    @staticmethod
    def includes(choice: list[str] | None, channel: str) -> bool:
        return channel == WEB or choice is None or channel in choice
