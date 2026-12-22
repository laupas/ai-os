import base64
import hashlib
import hmac
import secrets
import struct
from datetime import datetime
from urllib.parse import quote

STEP = 30
DIGITS = 6
DRIFT = 1
"""Steps either side of now still taken: a phone's clock is rarely exact."""


class Totp:
    """Time-based one-time codes (RFC 6238: SHA-1, 30 seconds, 6 digits), what every
    authenticator app makes from a shared secret."""

    @staticmethod
    def new_secret() -> str:
        return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")

    @staticmethod
    def step_at(at: datetime) -> int:
        return int(at.timestamp()) // STEP

    @staticmethod
    def code(secret: str, step: int) -> str:
        key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
        digest = hmac.new(key, struct.pack(">Q", step), hashlib.sha1).digest()
        offset = digest[-1] & 0x0F
        number = struct.unpack(">I", digest[offset : offset + 4])[0] & 0x7FFFFFFF
        return f"{number % 10**DIGITS:0{DIGITS}d}"

    @classmethod
    def match(cls, secret: str, code: str, at: datetime, after_step: int = 0) -> int | None:
        """The step `code` is right for, near `at` and later than `after_step`; None
        when it is not."""
        given = "".join(code.split())
        if len(given) != DIGITS or not given.isdigit():
            return None
        now = cls.step_at(at)
        for step in range(now - DRIFT, now + DRIFT + 1):
            if step > after_step and hmac.compare_digest(cls.code(secret, step), given):
                return step
        return None

    @staticmethod
    def uri(secret: str, account: str, issuer: str = "ai-os") -> str:
        """What the app's QR code holds."""
        label = quote(f"{issuer}:{account}")
        return f"otpauth://totp/{label}?secret={secret}&issuer={quote(issuer)}"
