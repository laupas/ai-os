import re
from datetime import datetime
from typing import Any, ClassVar
from zoneinfo import ZoneInfo

from croniter import croniter
from pydantic import BaseModel, Field, model_validator


class Trigger(BaseModel):
    """A prompt (or a workflow) ai-os runs by itself, on cron times, once, or when
    a webhook calls it, for one user.

    Its `id` is its name and the name of its file (`triggers/<id>.yaml`), as for
    agents and skills. `aliases` are the ids it had before (a rename, or the random
    id of a trigger made before 2026-12-15): a webhook called by an old id and usage
    recorded under one still find it.

    Each run is a new conversation that runs as `user_id` and is opened where that
    user chose to get runs (`User.reach`: their Slack DM, the web console, ...), or
    on the trigger's own `channels`. With `team_id` the conversation is also shared
    with that team.

    With `workflow` instead of `prompt`, each firing starts a run of that workflow
    as the user, with `inputs`; what a webhook sent is added to them.

    With `sync`, each firing mirrors that storage's folder (SharePoint, Google Drive)
    with the user's own sign-in to the storage's connector (`StorageSync`); no agent
    runs and nothing is sent.
    """

    NAME: ClassVar[re.Pattern[str]] = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
    """What a new name may be. Checked where one is given (the console, a rename,
    the migration), not on loading, so an odd file name never stops the rest loading."""

    id: str
    aliases: list[str] = []
    """Ids it had before; only for finding it by an old one (`TriggerFinder`)."""
    title: str | None = None
    """What its runs' conversations are called; None: its name. For runs made for the
    moment (`FollowUpSource`, such as a goal's follow-up), whose id says nothing."""
    prompt: str = ""
    workflow: str | None = None
    """The workflow each firing starts instead of a prompt."""
    inputs: dict[str, Any] = {}
    """The workflow's inputs."""
    sync: str | None = None
    """The storage whose folder each firing mirrors, instead of a prompt."""
    cron: list[str] = []
    """Five-field cron expressions in `timezone`; the earliest next one fires."""
    once_at: datetime | None = None
    """A single run instead of cron. Deleted after it fired."""
    timezone: str = "Europe/Zurich"
    user_id: str
    """Who the run is for: it runs with their permissions and reaches them."""
    agent: str | None = None
    """The agent each run goes to straight away; None asks the orchestrator."""
    team_id: str | None = None
    """A team each run's conversation is shared with: its members see it and may
    write in it. Only a team `user_id` is in; otherwise the run is not shared."""
    channels: list[str] | None = Field(default=None, max_length=16)
    """The chat channels each run opens on (`slack`, `teams`, ...), besides the web
    console, which always has it. None: wherever its user chose to get runs. Only for
    a prompt: a workflow reaches its user where they get questions."""
    quiet: bool = False
    """Only reports when something needs attention: the prompt is a checklist, and a
    run whose agent calls `nothing_to_report` sends nothing and keeps no
    conversation (`QuietTriggerRun`). Only for a prompt, not a workflow."""
    enabled: bool = True
    max_lateness_minutes: int = 60
    """A run that is later than this (e.g. after downtime) is skipped, not replayed."""
    webhook: bool = False
    """A POST to `/hooks/triggers/<name>` with its token also starts a run. The token
    is an `ApiToken` in the data dir (`TriggerWebhookTokens`), never in the
    configuration repository: a trigger restored from there needs a new one."""
    last_fired_at: datetime | None = None
    created_at: datetime | None = None

    @model_validator(mode="before")
    @classmethod
    def _read_older_documents(cls, data: Any) -> Any:
        # Before 2026-11-01 a schedule (a trigger now) named a channel and address to post to and a
        # `run_as_user_id`; the place is now the user's, so only the user is kept.
        if not isinstance(data, dict):
            return data
        if "user_id" not in data and "run_as_user_id" in data:
            data = {**data, "user_id": data["run_as_user_id"]}
        # Before 2026-12-15 a trigger had a random id and a `name`; `TriggerNamesMigration`
        # moves it to a file named after it, and reads the name from the file for that.
        # Before 2026-12-17 the webhook token's hash was kept here; that token is no
        # longer good for anything, but the trigger still has a webhook.
        if "webhook_token_sha256" in data and "webhook" not in data:
            data = {**data, "webhook": data["webhook_token_sha256"] is not None}
        dropped = ("channel", "address", "run_as_user_id", "name", "webhook_token_sha256")
        return {k: v for k, v in data.items() if k not in dropped}

    @model_validator(mode="after")
    def _check_timing(self) -> "Trigger":
        kinds = [bool(self.prompt.strip()), self.workflow is not None, self.sync is not None]
        if sum(kinds) != 1:
            raise ValueError("set one of a `prompt`, a `workflow` or a `sync`")
        if self.sync is not None and (self.agent or self.channels is not None or self.quiet):
            raise ValueError("a trigger that syncs a storage names no agent or channels")
        if self.workflow is not None and self.agent is not None:
            raise ValueError("a trigger that starts a workflow names no agent")
        if self.workflow is not None and self.channels is not None:
            raise ValueError("a trigger that starts a workflow names no channels")
        if self.workflow is not None and self.quiet:
            raise ValueError("a trigger that starts a workflow cannot be quiet")
        if self.cron and self.once_at is not None:
            raise ValueError("set either `cron` or `once_at`, not both")
        if not self.cron and self.once_at is None and not self.webhook:
            raise ValueError("set `cron`, `once_at` or a webhook")
        for expression in self.cron:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        ZoneInfo(self.timezone)  # raises for an unknown zone
        if self.once_at is not None and self.once_at.tzinfo is None:
            raise ValueError("`once_at` needs a timezone offset")
        return self
