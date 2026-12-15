import base64
import hashlib
import hmac
import time


class SvixSignature:
    """Checks a webhook signed the Svix way, as Resend signs its webhooks:
    HMAC-SHA256 over `<svix-id>.<svix-timestamp>.<body>` with the secret after
    `whsec_`, base64, in `svix-signature` as one or more `v1,<signature>`. A
    timestamp further than `TOLERANCE` from now is refused, so a recorded call
    cannot be replayed later."""

    TOLERANCE = 300

    def __init__(self, secret: str) -> None:
        key = secret.removeprefix("whsec_")
        self._key = base64.b64decode(key + "=" * (-len(key) % 4))

    def valid(
        self,
        message_id: str,
        timestamp: str,
        signatures: str,
        body: bytes,
        now: float | None = None,
    ) -> bool:
        try:
            sent = int(timestamp)
        except ValueError:
            return False
        if abs((now if now is not None else time.time()) - sent) > self.TOLERANCE:
            return False
        signed = f"{message_id}.{timestamp}.".encode() + body
        expected = base64.b64encode(hmac.new(self._key, signed, hashlib.sha256).digest()).decode()
        for entry in signatures.split():
            version, _, signature = entry.partition(",")
            if version == "v1" and hmac.compare_digest(signature, expected):
                return True
        return False

    def sign(self, message_id: str, timestamp: str, body: bytes) -> str:
        """The header value for `body`: for tests and for trying a setup by hand."""
        signed = f"{message_id}.{timestamp}.".encode() + body
        return (
            "v1," + base64.b64encode(hmac.new(self._key, signed, hashlib.sha256).digest()).decode()
        )
