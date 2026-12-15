import logging
from pathlib import Path
from typing import Any

from aios.common.clock import Clock
from aios.connectors.connector_token_files import ConnectorTokenFiles
from aios.entities.connectors.connector import Connector
from aios.entities.connectors.connector_token import ConnectorToken
from aios.entities.connectors.sign_in_mode import SignInMode
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.variables.secret_box import SecretBox

log = logging.getLogger(__name__)

SECRET_FIELDS = ("access_token", "refresh_token", "client_secret")


class ConnectorTokens:
    """Connector sign-ins, one per connector and account, encrypted at rest.

    Everything handed out is decrypted; everything stored is encrypted with the same
    key as the console's secret variables (`AIOS_SECRETS_KEY`). A token that cannot be
    decrypted (the key changed) counts as not signed in, and so, for a turn, does
    one that has expired: its renewal failed (the service ended the session), and
    the user is asked to sign in again instead.

    A sign-in a turn handed to a code connector is also kept as a file
    (`ConnectorTokenFiles`), rewritten with every renewal and removed with the
    sign-in, so a long turn never works with a token that ran out meanwhile.
    """

    def __init__(
        self,
        tokens: Collection[ConnectorToken],
        box: SecretBox,
        clock: Clock | None = None,
        files: ConnectorTokenFiles | None = None,
    ) -> None:
        self._tokens = tokens
        self._box = box
        self._clock = clock or Clock()
        self._files = files

    @staticmethod
    def key(connector: str, user_id: str | None) -> str:
        return f"{connector}.shared" if user_id is None else f"{connector}.user.{user_id}"

    def shared(self, connector: str) -> ConnectorToken | None:
        return self._get(self.key(connector, None))

    def of_user(self, connector: str, user_id: str) -> ConnectorToken | None:
        return self._get(self.key(connector, user_id))

    def for_turn(self, connector: Connector, user: User | None) -> ConnectorToken | None:
        """The account a turn of `user` uses. A shared connector: the shared one. Per
        user: the user's own, the shared one only if the connector falls back to it.
        A run without a user takes the shared one, if there is one. An expired
        sign-in counts as none."""
        if user is None or connector.sign_in is SignInMode.SHARED:
            return self._live(self.shared(connector.id))
        own = self._live(self.of_user(connector.id, user.id))
        if own is not None or not connector.shared_fallback:
            return own
        return self._live(self.shared(connector.id))

    def expired(self, token: ConnectorToken) -> bool:
        """Whether its time is up: renewing it failed until it ran out."""
        return token.expires_at is not None and token.expires_at <= self._clock.now()

    def _live(self, token: ConnectorToken | None) -> ConnectorToken | None:
        return None if token is None or self.expired(token) else token

    def users_signed_in(self, connector: str) -> int:
        return len(
            self._tokens.filter(lambda t: t.connector == connector and t.user_id is not None)
        )

    def all(self) -> list[ConnectorToken]:
        return [t for t in (self._open(s) for s in self._tokens.all()) if t is not None]

    def file_of(self, token: ConnectorToken) -> Path | None:
        """The file that holds `token`'s access token from now on, kept current
        with every renewal; None without a place for such files."""
        if self._files is None:
            return None
        return self._files.write(token.id, token.access_token)

    async def put(self, token: ConnectorToken) -> ConnectorToken:
        token = token.model_copy(update={"id": self.key(token.connector, token.user_id)})
        await self._tokens.put(self._seal(token))
        if self._files is not None:
            self._files.refresh(token.id, token.access_token)
        return token

    async def delete(self, connector: str, user_id: str | None) -> None:
        key = self.key(connector, user_id)
        await self._tokens.delete(key)
        if self._files is not None:
            self._files.remove(key)

    async def migrate(self) -> None:
        """Moves each token to its key and encrypts it: the one token per connector
        from before 2026-11-06 becomes that connector's shared sign-in."""
        for stored in self._tokens.all():
            key = self.key(stored.connector, stored.user_id)
            if stored.id == key and stored.encrypted:
                continue
            token = self._open(stored)
            if token is None:
                continue
            await self.put(token)
            if stored.id != key:
                await self._tokens.delete(stored.id)
            log.info("moved connector sign-in %s to %s, encrypted", stored.id, key)

    def _get(self, key: str) -> ConnectorToken | None:
        stored = self._tokens.get(key)
        return self._open(stored) if stored is not None else None

    def _seal(self, token: ConnectorToken) -> ConnectorToken:
        fields = {f: self._box.encrypt(v) for f in SECRET_FIELDS if (v := getattr(token, f))}
        return token.model_copy(update={**fields, "encrypted": True})

    def _open(self, stored: ConnectorToken) -> ConnectorToken | None:
        if not stored.encrypted:
            return stored
        fields: dict[str, Any] = {"encrypted": False}
        for name in SECRET_FIELDS:
            value = getattr(stored, name)
            if value:
                fields[name] = self._box.decrypt(value)
                if fields[name] is None:
                    log.error("the sign-in %s cannot be decrypted; sign in again", stored.id)
                    return None
        return stored.model_copy(update=fields)
