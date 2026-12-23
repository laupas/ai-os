from pydantic import BaseModel, ConfigDict, Field


class InputPages(BaseModel):
    """How a connector tool pages its results, for `run_python` to fetch them all:
    the argument that asks for a page and the result field that names the next."""

    model_config = ConfigDict(extra="forbid")

    argument: str = Field(default="offset", min_length=1, max_length=60)
    """The tool's argument that takes the next page's value."""
    next: str = Field(default="next_offset", min_length=1, max_length=60)
    """The result field holding the next page's value; empty or missing ends it."""
    max: int = Field(default=100, ge=1, le=500)
    """Pages fetched at most."""
