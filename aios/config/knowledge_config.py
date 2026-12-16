from croniter import croniter
from pydantic import BaseModel, ConfigDict, Field, field_validator


class KnowledgeConfig(BaseModel):
    """Knowledge collections: when their sources are looked at again, and how large
    a file may be. Only changed files are read again."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    cron: list[str] = ["15 * * * *"]
    """When to look for changed files in every collection: five-field cron
    expressions in the `timezone` above; the earliest next one runs. `15 * * * *` is
    every hour at quarter past. Reindex in the console runs one at once."""
    max_file_mb: int = Field(50, ge=1, le=500)
    """The largest file that is uploaded or indexed, in megabytes."""

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, expressions: list[str]) -> list[str]:
        expressions = [e.strip() for e in expressions if e.strip()]
        if not expressions:
            raise ValueError("give at least one cron expression, e.g. 15 * * * *")
        for expression in expressions:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        return expressions
