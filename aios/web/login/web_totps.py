import hashlib
import hmac
import secrets
from datetime import datetime, timedelta

from aios.common.clock import Clock
from aios.entities.users.web_totp import WebTotp
from aios.storage.collection import Collection
from aios.variables.secret_box import SecretBox
from aios.web.login.totp import Totp

RECOVERY_CODES = 10
PENDING = timedelta(minutes=10)


class WebTotps:
    """The users' authenticator apps: set up, checked and removed here and nowhere
    else. The shared secret is stored encrypted; recovery codes are shown once and
    kept only as hashes."""

    def __init__(self, totps: Collection[WebTotp], box: SecretBox, clock: Clock) -> None:
        self._totps = totps
        self._box = box
        self._clock = clock
        self._pending: dict[str, tuple[str, datetime]] = {}

    def has(self, user_id: str) -> bool:
        return self._totps.get(user_id) is not None

    def user_ids(self) -> list[str]:
        return sorted(t.id for t in self._totps.all())

    def recovery_left(self, user_id: str) -> int:
        stored = self._totps.get(user_id)
        return len(stored.recovery) if stored else 0

    def begin(self, user_id: str) -> str:
        """A new secret for `user_id` to set up in their app; kept until `finish`
        (or minutes), and only then does it replace the app they have."""
        secret = Totp.new_secret()
        self._pending[user_id] = (secret, self._clock.now() + PENDING)
        return secret

    async def finish(self, user_id: str, code: str) -> list[str] | None:
        """The recovery codes once `code` proves the app from `begin` works; None
        when it does not (or nothing was begun)."""
        secret, expires = self._pending.get(user_id, ("", self._clock.now()))
        if not secret or expires <= self._clock.now():
            self._pending.pop(user_id, None)
            return None
        codes = await self.enroll(user_id, secret, code)
        if codes is not None:
            self._pending.pop(user_id, None)
        return codes

    async def enroll(self, user_id: str, secret: str, code: str) -> list[str] | None:
        """Keeps `secret` as `user_id`'s app if `code` is right for it, replacing any
        app before, and returns the new recovery codes; None when the code is wrong."""
        step = Totp.match(secret, code, self._clock.now())
        if step is None:
            return None
        codes = self._new_codes()
        await self._totps.put(
            WebTotp(
                id=user_id,
                secret=self._box.encrypt(secret),
                created_at=self._clock.now(),
                recovery=[self._hash(c) for c in codes],
                last_step=step,
            )
        )
        return codes

    async def verify(self, user_id: str, code: str) -> bool:
        """Whether `code` is the app's for now; each code counts once."""
        stored = self._totps.get(user_id)
        secret = self._box.decrypt(stored.secret) if stored else None
        if stored is None or secret is None:
            return False
        step = Totp.match(secret, code, self._clock.now(), stored.last_step)
        if step is None:
            return False
        await self._totps.put(stored.model_copy(update={"last_step": step}))
        return True

    async def use_recovery(self, user_id: str, code: str) -> bool:
        """Whether `code` is one of the unused recovery codes; it is used up then."""
        stored = self._totps.get(user_id)
        if stored is None:
            return False
        given = self._hash(code)
        match = next((h for h in stored.recovery if hmac.compare_digest(h, given)), None)
        if match is None:
            return False
        rest = [h for h in stored.recovery if h != match]
        await self._totps.put(stored.model_copy(update={"recovery": rest}))
        return True

    async def new_recovery(self, user_id: str) -> list[str]:
        """Fresh recovery codes in place of the old ones."""
        stored = self._totps.get(user_id)
        if stored is None:
            raise ValueError("no authenticator app is set up")
        codes = self._new_codes()
        await self._totps.put(
            stored.model_copy(update={"recovery": [self._hash(c) for c in codes]})
        )
        return codes

    async def clear(self, user_id: str) -> None:
        await self._totps.delete(user_id)

    @staticmethod
    def _new_codes() -> list[str]:
        made = [secrets.token_hex(5) for _ in range(RECOVERY_CODES)]
        return [f"{c[:5]}-{c[5:]}" for c in made]

    @staticmethod
    def _hash(code: str) -> str:
        cleaned = "".join(code.split()).replace("-", "").casefold()
        return hashlib.sha256(cleaned.encode()).hexdigest()
