from enum import StrEnum


class TokenKind(StrEnum):
    """What a token is for. Its value is part of the token itself
    (`aios_<kind>_…`, `TokenFormat`), so a token says what it is wherever it turns
    up, in a log or a repository, and a token of one kind never opens another's
    routes. The kind decides what the token opens; `ApiToken.subject` narrows it
    to one trigger, runner or embedded chat."""

    API = "api"
    """A user's program calling the console's API (`/api/…`) as that user, without
    `administer` or any other right that controls ai-os (`Authorizer.token_rights`)."""

    MCP = "mcp"
    """A user's MCP client: `/mcp`, as that user."""

    TRIGGER = "trg"
    """Starts one trigger through its webhook (`/hooks/triggers/<name>`)."""

    RUNNER_JOIN = "join"
    """Single use: a computer trades it for a runner's own token."""

    RUNNER = "run"
    """A runner's connection (`/hooks/runner/connect`)."""

    EMBED = "emb"
    """An embedded chat's frame (`/embed/<id>/…`), for its signed-in user or, in an
    anonymous embed, a visitor."""
