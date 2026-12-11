from pydantic import BaseModel


class RenameReport(BaseModel):
    """What a rename changes besides the thing itself, and where its old name is
    only written in text (a prompt), which it leaves for a person to change."""

    uses: list[str] = []
    mentions: list[str] = []
