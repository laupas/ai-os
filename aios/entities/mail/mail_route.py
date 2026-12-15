from typing import Any

from pydantic import BaseModel, model_validator

from aios.entities.mail.mail_route_match import MailRouteMatch
from aios.entities.mail.mail_route_senders import MailRouteSenders


class MailRoute(BaseModel):
    """Where a mail goes: to an agent, which answers as in a chat, or to a workflow,
    which gets the mail as inputs. `id` is its name (`mail-routes/<id>.yaml`).

    The mail is always data to the agent; `prompt` is the route's own instruction
    and is trusted, being configuration only administrators write."""

    id: str
    description: str = ""
    match: MailRouteMatch = MailRouteMatch()
    priority: int = 0
    """The highest priority among the matching routes wins; ties by id."""
    agent: str | None = None
    workflow: str | None = None
    inputs: dict[str, Any] = {}
    """A workflow route's fixed inputs; the mail's fields are added to them."""
    prompt: str | None = None
    """An agent route's instruction, put before the mail."""
    reply: bool = True
    """Whether the answer (the agent's, or the workflow's output) goes back by mail.
    Never to a sender who is not a known user."""
    senders: MailRouteSenders = MailRouteSenders.USERS
    run_as: str | None = None
    """The user (id or name) a route for `anyone` runs as."""
    enabled: bool = True

    @model_validator(mode="after")
    def _one_target(self) -> "MailRoute":
        if (self.agent is None) == (self.workflow is None):
            raise ValueError("a mail route names exactly one of agent or workflow")
        if self.senders is MailRouteSenders.ANYONE:
            if self.workflow is None:
                raise ValueError("a route for anyone must start a workflow")
            if not self.run_as:
                raise ValueError("a route for anyone needs run_as")
        return self
