from pydantic import BaseModel, ConfigDict, model_validator

from aios.config.login_missing import LoginMissing
from aios.config.web_auth_config import WebAuthConfig


class WebConfig(BaseModel):
    """The web console, on unless `enabled: false`.

    Who is asking is decided by `auth`: the console's own login page, or a login
    proxy whose word is checked here again, since anything on the network may reach
    the port directly. Without `auth` (or the older `access_*` / `dev_email`) the
    console does not start (`LoginMissing`): no login is ever guessed. A new
    installation gets `logins: [password]` written for it (`ConfigRepoBootstrap`).
    """

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = True
    port: int = 8080
    auth: WebAuthConfig | None = None
    access_team_domain: str | None = None
    """Older form of `auth: {mode: cloudflare, team_domain: …}`, still read."""
    access_aud: str | None = None
    """Older form of `auth.audience` for Cloudflare, still read."""
    public_url: str | None = None
    """Where browsers reach the console, e.g. https://ai-os.example.com; used for
    OAuth redirects. Unset, it is taken from the request's host."""
    trusted_proxies: list[str] = [
        "127.0.0.0/8",
        "10.0.0.0/8",
        "172.16.0.0/12",
        "192.168.0.0/16",
        "::1/128",
        "fc00::/7",
    ]
    """Addresses or networks (CIDR) of the proxies in front (Traefik, a tunnel).
    Only from these is the client's address in `CF-Connecting-IP`, `X-Real-IP` or
    `X-Forwarded-For` believed; from anywhere else the connection's own address
    counts, so nobody can pose as another address. Default: private networks."""
    dev_email: str | None = None
    """Only for running locally: treat every request as this address. Never set it
    on a deployed instance."""

    @model_validator(mode="after")
    def _passkeys_need_an_address(self) -> "WebConfig":
        if self.auth is not None and "passkey" in self.auth.own_logins():
            if not self.public_url or not self.public_url.startswith(
                ("https://", "http://localhost")
            ):
                raise ValueError(
                    "web.auth passkey needs web.public_url, an https address (or "
                    "http://localhost): each passkey is bound to that host"
                )
        return self

    def effective_auth(self) -> WebAuthConfig:
        """`auth`, or what the older keys mean; `LoginMissing` when nothing is set."""
        if self.auth is not None:
            return self.auth
        if self.access_team_domain and self.access_aud:
            return WebAuthConfig(
                mode="cloudflare", team_domain=self.access_team_domain, audience=self.access_aud
            )
        if self.dev_email:
            return WebAuthConfig(mode="dev", dev_email=self.dev_email)
        raise LoginMissing()
