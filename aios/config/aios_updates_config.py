import re

from croniter import croniter
from pydantic import BaseModel, ConfigDict, field_validator

REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


class AiosUpdatesConfig(BaseModel):
    """The scheduled check for a newer version of ai-os itself. It only tells: ai-os
    cannot replace its own container."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = True
    """On, ai-os asks GitHub on the cron times below (and once at the first start) and
    tells the owners about a newer version, once per version. It sends nothing about
    this installation. Off, Check now under Settings still works."""
    cron: list[str] = ["0 6 * * 1"]
    """When to check: five-field cron expressions in the `timezone` above; the earliest
    next one runs. `0 6 * * 1` is Mondays at 06:00."""
    repo: str = "laupas/ai-os"
    """The GitHub repository (`owner/name`) whose newest version counts: its newest
    release, or without releases the version in `pyproject.toml` on its default branch.
    A fork points at its own."""
    hint: str = ""
    """How this installation is updated, told with the news; e.g. the command that
    rebuilds or pulls the image."""

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, expressions: list[str]) -> list[str]:
        expressions = [e.strip() for e in expressions if e.strip()]
        if not expressions:
            raise ValueError("give at least one cron expression, e.g. 0 6 * * 1")
        for expression in expressions:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        return expressions

    @field_validator("repo")
    @classmethod
    def _valid_repo(cls, repo: str) -> str:
        repo = repo.strip()
        if not REPO.match(repo):
            raise ValueError(f"give the repository as owner/name, e.g. laupas/ai-os, not {repo!r}")
        return repo
