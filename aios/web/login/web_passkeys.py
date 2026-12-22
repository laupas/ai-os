import hashlib
import json
import secrets
from datetime import datetime, timedelta
from typing import Any

from webauthn import (
    generate_authentication_options,
    generate_registration_options,
    options_to_json,
    verify_authentication_response,
    verify_registration_response,
)
from webauthn.helpers import base64url_to_bytes, bytes_to_base64url
from webauthn.helpers.exceptions import WebAuthnException
from webauthn.helpers.structs import (
    AuthenticatorSelectionCriteria,
    AuthenticatorTransport,
    PublicKeyCredentialDescriptor,
    ResidentKeyRequirement,
    UserVerificationRequirement,
)

from aios.common.clock import Clock
from aios.entities.users.user import User
from aios.entities.users.web_passkey import WebPasskey
from aios.storage.collection import Collection
from aios.web.login.passkey_party import PasskeyParty

CHALLENGE_LIFE = timedelta(minutes=5)
MAX_CHALLENGES = 1000
MAX_PER_USER = 20


class WebPasskeys:
    """The users' passkeys: added, checked and removed here and nowhere else.

    A passkey is found by the browser itself (a discoverable credential), so the
    login page asks for no name. Every passkey must verify its user (biometrics or
    a PIN), and every challenge is random, works once and lives minutes. The user
    handle given to the device is the user's id, never their address."""

    def __init__(self, passkeys: Collection[WebPasskey], clock: Clock) -> None:
        self._passkeys = passkeys
        self._clock = clock
        self._challenges: dict[str, tuple[bytes, datetime]] = {}

    def of_user(self, user_id: str) -> list[WebPasskey]:
        found = [p for p in self._passkeys.all() if p.user_id == user_id]
        return sorted(found, key=lambda p: p.created_at)

    def user_ids(self) -> list[str]:
        return sorted({p.user_id for p in self._passkeys.all()})

    def has(self, user_id: str) -> bool:
        return any(p.user_id == user_id for p in self._passkeys.all())

    def stamp(self, user_id: str) -> str:
        """Changes whenever one of the user's passkeys is removed (or added), which
        ends the sessions a passkey made."""
        ids = ",".join(sorted(p.id for p in self.of_user(user_id)))
        return hashlib.sha256(ids.encode()).hexdigest()[:16] if ids else ""

    def registration_options(self, user: User, address: str, party: PasskeyParty) -> dict[str, Any]:
        """What the browser needs to make a new passkey for `user`."""
        challenge = self._remember(f"add:{user.id}")
        options = generate_registration_options(
            rp_id=party.rp_id,
            rp_name=party.name,
            user_id=user.id.encode(),
            user_name=address,
            user_display_name=user.name,
            challenge=challenge,
            authenticator_selection=AuthenticatorSelectionCriteria(
                resident_key=ResidentKeyRequirement.REQUIRED,
                user_verification=UserVerificationRequirement.REQUIRED,
            ),
            exclude_credentials=[
                PublicKeyCredentialDescriptor(id=base64url_to_bytes(p.credential_id))
                for p in self.of_user(user.id)
            ],
        )
        return json.loads(options_to_json(options))

    async def register(
        self, user: User, party: PasskeyParty, credential: dict[str, Any], name: str
    ) -> WebPasskey:
        """Keeps the passkey the browser made; `ValueError` when it does not check out."""
        challenge = self._take(f"add:{user.id}")
        if challenge is None:
            raise ValueError("the passkey took too long; start again")
        if len(self.of_user(user.id)) >= MAX_PER_USER:
            raise ValueError(f"at most {MAX_PER_USER} passkeys each")
        try:
            verified = verify_registration_response(
                credential=credential,
                expected_challenge=challenge,
                expected_rp_id=party.rp_id,
                expected_origin=party.origin,
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, KeyError, TypeError) as exc:
            raise ValueError(f"the passkey could not be checked: {exc}") from exc
        credential_id = bytes_to_base64url(verified.credential_id)
        if self._by_credential(credential_id) is not None:
            raise ValueError("this passkey is added already")
        transports = credential.get("response", {}).get("transports") or []
        known = {t.value for t in AuthenticatorTransport}
        passkey = WebPasskey(
            id=self._key(credential_id),
            credential_id=credential_id,
            user_id=user.id,
            name=(name.strip() or "Passkey")[:60],
            public_key=bytes_to_base64url(verified.credential_public_key),
            sign_count=verified.sign_count,
            transports=[t for t in transports if t in known],
            backed_up=verified.credential_backed_up,
            created_at=self._clock.now(),
        )
        await self._passkeys.put(passkey)
        return passkey

    def authentication_options(self, party: PasskeyParty) -> tuple[str, dict[str, Any]]:
        """A challenge (with the id to answer it by) for any passkey of this host."""
        challenge_id = secrets.token_urlsafe(18)
        challenge = self._remember(f"in:{challenge_id}")
        options = generate_authentication_options(
            rp_id=party.rp_id,
            challenge=challenge,
            user_verification=UserVerificationRequirement.REQUIRED,
        )
        return challenge_id, json.loads(options_to_json(options))

    async def authenticate(
        self, party: PasskeyParty, challenge_id: str, credential: dict[str, Any]
    ) -> str | None:
        """The id of the user whose passkey answered the challenge; None otherwise."""
        challenge = self._take(f"in:{challenge_id}")
        passkey = self._by_credential(str(credential.get("id", "")))
        if challenge is None or passkey is None:
            return None
        handle = credential.get("response", {}).get("userHandle")
        if handle and base64url_to_bytes(handle) != passkey.user_id.encode():
            return None
        try:
            verified = verify_authentication_response(
                credential=credential,
                expected_challenge=challenge,
                expected_rp_id=party.rp_id,
                expected_origin=party.origin,
                credential_public_key=base64url_to_bytes(passkey.public_key),
                credential_current_sign_count=passkey.sign_count,
                require_user_verification=True,
            )
        except (WebAuthnException, ValueError, KeyError, TypeError):
            return None
        await self._passkeys.put(
            passkey.model_copy(
                update={
                    "sign_count": verified.new_sign_count,
                    "backed_up": verified.credential_backed_up,
                    "last_used_at": self._clock.now(),
                }
            )
        )
        return passkey.user_id

    async def remove(self, user_id: str, passkey_id: str) -> bool:
        passkey = self._passkeys.get(passkey_id)
        if passkey is None or passkey.user_id != user_id:
            return False
        await self._passkeys.delete(passkey_id)
        return True

    async def clear(self, user_id: str) -> None:
        for passkey in self.of_user(user_id):
            await self._passkeys.delete(passkey.id)

    def _by_credential(self, credential_id: str) -> WebPasskey | None:
        return self._passkeys.get(self._key(credential_id)) if credential_id else None

    def _remember(self, key: str) -> bytes:
        self._prune()
        if len(self._challenges) >= MAX_CHALLENGES:
            self._challenges.pop(next(iter(self._challenges)))
        challenge = secrets.token_bytes(32)
        self._challenges[key] = (challenge, self._clock.now() + CHALLENGE_LIFE)
        return challenge

    def _take(self, key: str) -> bytes | None:
        self._prune()
        found = self._challenges.pop(key, None)
        return found[0] if found else None

    def _prune(self) -> None:
        now = self._clock.now()
        for key in [k for k, (_, until) in self._challenges.items() if until <= now]:
            del self._challenges[key]

    @staticmethod
    def _key(credential_id: str) -> str:
        return hashlib.sha256(credential_id.encode()).hexdigest()[:40]
