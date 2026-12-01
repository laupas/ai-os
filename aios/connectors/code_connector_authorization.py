from pydantic import BaseModel


class CodeConnectorAuthorization(BaseModel):
    """Where to send the browser for a code connector that signs its users in
    itself: its answer to `server.py sign-in start`. ai-os adds `response_type`,
    `client_id`, `redirect_uri`, `state` and, with `pkce`, the code challenge."""

    authorization_endpoint: str
    client_id: str
    scopes: list[str] = []
    params: dict[str, str] = {}
    """Extra authorization parameters, e.g. `response_mode`."""
    pkce: bool = True
    """False when whoever redeems the code cannot send a code verifier."""
