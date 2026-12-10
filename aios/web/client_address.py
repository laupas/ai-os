import ipaddress

from aiohttp import web

HEADERS = ("CF-Connecting-IP", "X-Real-IP")


class ClientAddress:
    """Where a request really comes from. Behind a proxy the connection is the
    proxy's, and the client is in a header the proxy sets; that header is believed
    only when the connection comes from `trusted_proxies`, or anyone could choose
    their own address by sending it.

    `X-Forwarded-For` is read from the right: each proxy appends whom it saw, so the
    last address that is not one of `trusted_proxies` is the client, and whatever a
    client put further left is ignored. `CF-Connecting-IP` and `X-Real-IP` are only
    the fallback, for a proxy that sends no `X-Forwarded-For`: a proxy that passes
    them through unchanged would let a client choose them."""

    def __init__(self, trusted_proxies: list[str]) -> None:
        self._networks = [ipaddress.ip_network(p, strict=False) for p in trusted_proxies]

    def of(self, request: web.Request) -> str:
        remote = request.remote or ""
        if not self._trusted(remote):
            return remote
        hops = [h.strip() for h in request.headers.get("X-Forwarded-For", "").split(",")]
        hops = [h for h in hops if h]
        if hops:
            for hop in reversed(hops):
                if not self._trusted(hop):
                    return hop[:64]
            return hops[0][:64]
        for header in HEADERS:
            value = request.headers.get(header, "").strip()
            if value:
                return value[:64]
        return remote[:64]

    def _trusted(self, remote: str) -> bool:
        try:
            address = ipaddress.ip_address(remote)
        except ValueError:
            return False
        return any(address in network for network in self._networks)
