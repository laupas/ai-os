from pydantic import BaseModel, Field


class ReachRequest(BaseModel):
    """The caller's own choice of where ai-os reaches them (`Reach`): per kind of
    conversation, chat channels besides the console (None for every one, empty for
    the console only); for messages, the one way they go out on (None: the first)."""

    runs: list[str] | None = Field(default=None, max_length=16)
    questions: list[str] | None = Field(default=None, max_length=16)
    system: list[str] | None = Field(default=None, max_length=16)
    messages: list[str] | None = Field(default=None, max_length=1)

    def chat_names(self) -> set[str]:
        return {*(self.runs or []), *(self.questions or []), *(self.system or [])}
