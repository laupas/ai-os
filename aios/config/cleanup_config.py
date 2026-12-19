from croniter import croniter
from pydantic import BaseModel, ConfigDict, Field, field_validator


class CleanupConfig(BaseModel):
    """The scheduled data cleanup: what is deleted after how many days. Each kind is
    kept for ever unless it has a number; what is deleted is gone, backups aside."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = False
    """Off, nothing is deleted by itself; Run now under Settings still works."""
    cron: list[str] = ["30 3 * * *"]
    """When to clean: five-field cron expressions in the `timezone` above; the earliest
    next one runs. `30 3 * * *` is daily at 03:30."""
    conversations: int | None = Field(None, ge=1)
    """Days without a new message after which a whole conversation is deleted, with its
    messages, artifacts and images. One with an open question or an unfinished workflow
    run is kept."""
    messages: int | None = Field(None, ge=1)
    """Days after which single messages (with their artifacts and images) are deleted
    from conversations that are kept. The agent's own session is not touched."""
    workflow_runs: int | None = Field(None, ge=1)
    """Days after a workflow run finished (done, failed or cancelled) that it is
    deleted. Running and waiting runs are kept."""
    trigger_runs: int | None = Field(None, ge=1)
    """Days after a trigger's run ended that its record (when, how it ended, what it
    used) is deleted from the trigger's history. Its conversation is not touched."""
    goals: int | None = Field(None, ge=1)
    """Days after a goal ended (done or dropped) that it is deleted, with its log. Its
    conversations stay; open, working and waiting goals are kept however old."""
    approvals: int | None = Field(None, ge=1)
    """Days after which answered or expired questions and approvals are deleted.
    Open ones are kept."""
    transcripts: int | None = Field(None, ge=1)
    """Days without change after which the agents' session transcripts (in
    `CLAUDE_CONFIG_DIR/projects`) are deleted. A conversation whose transcript is gone
    goes on in a new session, without the earlier context."""
    usage: int | None = Field(None, ge=1)
    """Days after which usage statistics are deleted; whole months only, so a month
    goes once all of it is older."""
    knowledge: int | None = Field(None, ge=1)
    """Days after which the index of a knowledge collection that no
    longer exists is deleted. Deleting one in the console deletes its data at once;
    this catches one deleted in the configuration repository itself."""
    storages: int | None = Field(None, ge=1)
    """Days after which the files of a storage that no longer exists are deleted,
    counted from their last change. Deleting one in the console deletes its files
    at once; this catches one deleted in the configuration repository itself."""
    audit: int | None = Field(None, ge=1)
    """Days after which entries of the audit trail are deleted. Each cleanup that
    deletes something is itself recorded there."""

    def days(self, part: str) -> int | None:
        return getattr(self, part)

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, expressions: list[str]) -> list[str]:
        expressions = [e.strip() for e in expressions if e.strip()]
        if not expressions:
            raise ValueError("give at least one cron expression, e.g. 30 3 * * *")
        for expression in expressions:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        return expressions
