from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from aios.tools.input_pages import InputPages


class ConnectorInput(BaseModel):
    """Data `run_python` fetches from a connector tool before the script runs, as
    `/in/<name>.json`: a list of the results, one per page."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]{0,59}$")
    connector: str = Field(min_length=1, max_length=60)
    tool: str = Field(min_length=1, max_length=120)
    arguments: dict[str, Any] = {}
    pages: InputPages | None = None
    """Set for a tool that pages: every page is fetched."""
