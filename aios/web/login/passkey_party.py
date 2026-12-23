from urllib.parse import urlsplit

from pydantic import BaseModel


class PasskeyParty(BaseModel):
    """Who a passkey belongs to, as WebAuthn checks it: the console's host (`rp_id`)
    and the address its pages come from (`origin`), both from `web.public_url`."""

    rp_id: str
    origin: str
    name: str = "ai-os"

    @classmethod
    def of(cls, public_url: str | None) -> "PasskeyParty | None":
        parts = urlsplit(public_url or "")
        if not parts.hostname or parts.scheme not in ("https", "http"):
            return None
        return cls(rp_id=parts.hostname, origin=f"{parts.scheme}://{parts.netloc}")
