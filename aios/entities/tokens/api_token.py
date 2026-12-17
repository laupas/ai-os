from datetime import datetime

from pydantic import BaseModel

from aios.entities.tokens.token_kind import TokenKind


class ApiToken(BaseModel):
    """A token that is not the console's cookie: what a program, a runner or an
    embedded chat's frame sends as `Authorization: Bearer`. `id` is the SHA-256 of
    the token: the token itself is kept nowhere, so the data dir cannot be turned
    into tokens. In the data dir, never in git.

    Whose rights it carries is `user_id` (None for a runner, which is no user);
    what it is bound to is `subject` (a trigger, a runner, an embedded chat), which
    the route that takes it checks."""

    id: str
    kind: TokenKind
    name: str = ""
    """What its owner calls it ("Claude Code on the laptop")."""
    user_id: str | None = None
    subject: str | None = None
    mode: str = ""
    """For a token made through a login (an embedded chat's): that login's mode; a
    token of another mode does not count."""
    stamp: str = ""
    """That login's stamp for the user; when it changes, the token ends. Empty: not
    bound to a login."""
    created_by: str | None = None
    """The user who made it, for the list and the audit trail."""
    created_at: datetime
    expires_at: datetime | None = None
    """None: until it is revoked (a trigger's or a runner's)."""
    idle_minutes: int | None = None
    """Ends after this long without a request; None: only at `expires_at`."""
    read_only: bool = False
    """An API token that may only read (GET); anything that changes is refused."""
    last_used_at: datetime | None = None
    last_used_from: str = ""
    user_agent: str = ""
    address: str = ""
    """Where it was made from, as the request said."""
