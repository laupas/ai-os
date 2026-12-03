from croniter import croniter
from pydantic import BaseModel, ConfigDict, field_validator

from aios.config.store_update_mode import StoreUpdateMode


class StoreUpdatesConfig(BaseModel):
    """The scheduled check for newer versions of what was installed from the Store."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = False
    """Off, nothing is checked by itself; Check now on the Store page still works."""
    cron: list[str] = ["0 6 * * *"]
    """When to check: five-field cron expressions in the `timezone` above; the earliest
    next one runs. `0 6 * * *` is daily at 06:00, `0 6 * * 1` Mondays at 06:00."""
    mode: StoreUpdateMode = StoreUpdateMode.NOTIFY
    """`notify` tells the owners what is new; `update` installs it and tells them what
    was installed. An update keeps who has an item and its own settings, as Update does."""
    include_code: bool = False
    """With `update`: install new versions of code connectors too. They are programs
    that run on this server, so they are only offered by default."""

    @field_validator("cron")
    @classmethod
    def _valid_cron(cls, expressions: list[str]) -> list[str]:
        expressions = [e.strip() for e in expressions if e.strip()]
        if not expressions:
            raise ValueError("give at least one cron expression, e.g. 0 6 * * *")
        for expression in expressions:
            if not croniter.is_valid(expression):
                raise ValueError(f"invalid cron expression: {expression!r}")
        return expressions
