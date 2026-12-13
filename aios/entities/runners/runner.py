from datetime import datetime

from pydantic import BaseModel

from aios.entities.runners.host_access import HostAccess
from aios.entities.users.audience_entry import AudienceEntry


class Runner(BaseModel):
    """A computer that runs agents for ai-os, such as a Mac on a desk. It connects
    to ai-os itself, so it needs no open port. `id` is its name.

    An agent runs on it when the runner has every label of `Agent.runs_on`, the
    turn's user may use it, and it has room. Its settings are configuration, in
    the repository (`runners/<name>.yaml`); what joining sets (the token hash, the
    computer's key, the join token's hash) stays in the data dir.
    """

    id: str
    labels: list[str] = []
    """What agents select it by; its name counts as the label `runner:<name>`."""
    owner_id: str | None = None
    """Only this user's turns run on it. None: a shared runner, for `available_to`."""
    available_to: list[AudienceEntry] | None = None
    """For a shared runner, whose turns may run on it. None: administrators only."""
    max_host_access: HostAccess = HostAccess.SANDBOX
    """The most an agent may reach on this computer."""
    read_roots: list[str] = []
    """Folders on the runner the file tools may read (from `files` up)."""
    write_roots: list[str] = []
    """Folders on the runner the file tools may write (from `files` up)."""
    max_parallel: int = 4
    """How many runs it takes at once."""
    overflow: bool = False
    """It takes turns of agents that run in ai-os when ai-os has no slot free
    (`agent.overflow_after_seconds`), for the users it is open to, always with
    `sandbox` access."""
    enabled: bool = True
    token_sha256: str | None = None
    """The hash of the runner's secret, set when it joined."""
    public_key: str | None = None
    """The runner's X25519 key (base64): the Claude credentials are sealed to it."""
    join_sha256: str | None = None
    """The hash of the single-use join token, until it is used."""
    join_expires_at: datetime | None = None
    joined_at: datetime | None = None

    @property
    def name(self) -> str:
        return self.id

    def all_labels(self) -> set[str]:
        return {*self.labels, f"runner:{self.id}"}
