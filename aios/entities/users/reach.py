from pydantic import BaseModel, Field

WEB = "web"


class Reach(BaseModel):
    """Where ai-os opens a conversation for a user that nobody wrote into first, by
    kind. Each kind lists chat channels (`slack`, `teams`, `signal`, ...). The web
    console is always one of them: it keeps every conversation and asks for no
    attention. None: every channel the user has an account on; empty: the console
    only. If none of the chosen channels can reach them, every one is used, so
    nothing is lost."""

    runs: list[str] | None = Field(default=None, max_length=16)
    """A trigger's run, and an agent that another agent started."""
    questions: list[str] | None = Field(default=None, max_length=16)
    """A workflow run that needs an answer from them, or that failed."""

    @staticmethod
    def includes(choice: list[str] | None, channel: str) -> bool:
        return channel == WEB or choice is None or channel in choice
