from pydantic import BaseModel


class PreviewField(BaseModel):
    """A short fact about what is approved, such as the recipient."""

    label: str
    value: str
