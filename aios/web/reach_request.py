from pydantic import BaseModel, Field


class ReachRequest(BaseModel):
    """The caller's own choice of where conversations they did not start are opened:
    per kind, chat channels besides the console; None for every one, empty for the
    console only."""

    runs: list[str] | None = Field(default=None, max_length=16)
    questions: list[str] | None = Field(default=None, max_length=16)

    def names(self) -> set[str]:
        return {*(self.runs or []), *(self.questions or [])}
