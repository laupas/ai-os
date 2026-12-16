import base64
import hashlib
import logging
import secrets
from datetime import timedelta
from typing import Any
from urllib.parse import urlencode

from aios.common.clock import Clock
from aios.connectors.code_connector_sign_in import CodeConnectorSignIn
from aios.connectors.code_connectors import CodeConnectors
from aios.connectors.connector_account_reader import ConnectorAccountReader
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.connector_tokens import ConnectorTokens
from aios.connectors.finished_sign_in import FinishedSignIn
from aios.connectors.oauth_client import OAuthClient
from aios.connectors.oauth_error import OAuthError
from aios.connectors.oauth_metadata import OAuthMetadata
from aios.connectors.pending_sign_in import PendingSignIn
from aios.entities.connectors.connector_token import ConnectorToken

log = logging.getLogger(__name__)

PENDING_FOR = timedelta(minutes=15)
RENEW_BEFORE = timedelta(minutes=45)
"""How long before it expires a token is renewed: a turn takes the token it finds
along, so this is about the least a turn starts with. A token that lives less than
twice as long is renewed halfway instead, and one whose lifetime is unknown
`RENEW_AT_LEAST` ahead."""
RENEW_AT_LEAST = timedelta(minutes=10)
FRESH_AHEAD = timedelta(minutes=5)
"""How long a token `fresh` hands out still has to live."""
NOTE_LENGTH = 200
"""The most of a connector's `note` on a renewal that reaches the log."""


class ConnectorAuthorizer:
    """Signs a connector in with OAuth from the console, the way Claude Code's
    `/mcp` would, except that the browser comes back to ai-os instead of to a
    localhost port inside the container.

    `start` registers ai-os with the server (once per sign-in) and returns where to
    send the browser; `finish` exchanges the code for tokens. PKCE protects the
    code, and the single-use `state` ties the return to the start, which is what
    replaces the console's CSRF header on that one request.

    A connector with its own `oauth:` client (Google: no discovery, no
    registration) skips both and signs in with the client it names. A code
    connector that signs its users in itself names the client, and redeems and
    renews the tokens, through `CodeConnectorSignIn`; the rest stays here.

    A sign-in is for the shared account or for the account of the user who started
    it (`for_user`); who may start which is the caller's business. The token is
    stored for the user the sign-in was started for, never for whoever finishes it.
    """

    def __init__(
        self,
        connectors: ConnectorCatalog,
        tokens: ConnectorTokens,
        client: OAuthClient,
        clock: Clock,
        code_sign_in: CodeConnectorSignIn | None = None,
    ) -> None:
        self._connectors = connectors
        self._code_sign_in = code_sign_in or CodeConnectorSignIn(connectors)
        self._tokens = tokens
        self._client = client
        self._clock = clock
        self._pending: dict[str, PendingSignIn] = {}
        self._refused: dict[str, str] = {}
        """Expired sign-ins whose renewal the server refused, by id: a fingerprint of
        what was sent. Tried again only once that changes (a new sign-in, a new
        client secret) or ai-os restarts."""

    def url_of(self, name: str) -> str | None:
        """The connector's server address, if it is one that can be signed in to."""
        connector = self._connectors.get(name)
        url = connector.config.get("url") if connector else None
        return url if isinstance(url, str) and url.startswith("https://") else None

    def can_sign_in(self, name: str) -> bool:
        """A server at an https address that does not send its own `Authorization`
        header, or a code connector with an `oauth:` client."""
        connector = self._connectors.get(name)
        if connector is not None and CodeConnectors.is_code(connector):
            return self._connectors.signs_in(connector)
        return self.url_of(name) is not None and self.own_authorization(name) is None

    def own_authorization(self, name: str) -> str | None:
        """The `Authorization` header the connector sends itself (a token, as
        `${VAR}`), unfilled: such a server is not signed in to from the console."""
        connector = self._connectors.get(name)
        headers = connector.config.get("headers") if connector else None
        if not isinstance(headers, dict) or CodeConnectors.is_code(connector):
            return None
        value = next((v for k, v in headers.items() if str(k).lower() == "authorization"), None)
        return value if isinstance(value, str) and value.strip() else None

    async def start(
        self,
        name: str,
        user_id: str,
        redirect_uri: str,
        own_account: bool = False,
        user_name: str = "",
        conversation_id: str | None = None,
    ) -> str:
        """Where to send the browser. `own_account`: the sign-in is `user_id`'s own,
        otherwise the shared one. `conversation_id`: the conversation that asked for
        it, handed back by `finish`."""
        url = self.url_of(name)
        if not self.can_sign_in(name):
            raise OAuthError(
                "only a connector with an https address, or a code connector with an "
                "oauth client, can be signed in to"
            )
        configured = self._connectors.oauth_of(name)
        by_connector = self._code_sign_in.applies(name) and configured is None
        pkce = True
        if by_connector:
            asked = await self._code_sign_in.authorization(name, redirect_uri)
            meta = OAuthMetadata(
                authorization_endpoint=asked.authorization_endpoint,
                token_endpoint="",
                scopes=asked.scopes,
                params=asked.params,
            )
            client_id, client_secret, method = asked.client_id, None, "none"
            pkce = asked.pkce
        elif configured is None and url is not None:
            meta = await self._client.discover(url)
            client_id, client_secret, method = await self._client.register(meta, redirect_uri)
        else:
            assert configured is not None  # a code connector signs in only with its own client
            meta = OAuthMetadata(
                authorization_endpoint=configured.authorization_endpoint,
                token_endpoint=configured.token_endpoint,
                scopes=configured.scopes,
                params=configured.params,
            )
            client_id, client_secret = configured.client_id, configured.client_secret
            method = configured.auth_method
            pkce = configured.pkce
        verifier = secrets.token_urlsafe(48)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        state = secrets.token_urlsafe(24)
        self._drop_stale()
        self._pending[state] = PendingSignIn(
            connector=name,
            user_id=user_id,
            user_name=user_name,
            for_user=user_id if own_account else None,
            verifier=verifier,
            pkce=pkce,
            redirect_uri=redirect_uri,
            metadata=meta,
            client_id=client_id,
            client_secret=client_secret,
            auth_method=method,
            started_at=self._clock.now(),
            by_connector=by_connector,
            conversation_id=conversation_id,
        )
        query: dict[str, str] = {
            "response_type": "code",
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "state": state,
            **(
                {"code_challenge": challenge.decode().rstrip("="), "code_challenge_method": "S256"}
                if pkce
                else {}
            ),
            **meta.params,
        }
        if meta.resource:
            query["resource"] = meta.resource
        if meta.scopes:
            query["scope"] = " ".join(meta.scopes)
        separator = "&" if "?" in meta.authorization_endpoint else "?"
        return meta.authorization_endpoint + separator + urlencode(query)

    async def finish(
        self, state: str, code: str, user_id: str | None, user_name: str | None = None
    ) -> FinishedSignIn:
        """Says which sign-in it was, once its tokens are stored. `user_id` None:
        the caller proved by other means (a state cookie) that this browser started
        it, so whoever started it finishes it."""
        self._drop_stale()
        pending = self._pending.pop(state, None)
        if pending is None:
            raise OAuthError("this sign-in is unknown or expired; start it again")
        if user_id is not None and pending.user_id != user_id:
            raise OAuthError("this sign-in was started by somebody else")
        user_name = user_name or pending.user_name or pending.user_id
        if pending.by_connector:
            data = await self._code_sign_in.redeem(
                pending.connector, code, pending.redirect_uri, pending.verifier
            )
        else:
            data = await self._redeem(pending, code)
        now = self._clock.now()
        await self._tokens.put(
            ConnectorToken(
                id=ConnectorTokens.key(pending.connector, pending.for_user),
                connector=pending.connector,
                user_id=pending.for_user,
                token_endpoint=pending.metadata.token_endpoint,
                client_id=pending.client_id,
                client_secret=pending.client_secret,
                auth_method=pending.auth_method,
                resource=pending.metadata.resource,
                by_connector=pending.by_connector,
                signed_in_by=user_name,
                signed_in_at=now,
                **self._token_fields(data),
            )
        )
        account = "own account" if pending.for_user else "shared account"
        log.info("connector %s signed in by %s (%s)", pending.connector, user_name, account)
        return FinishedSignIn(
            connector=pending.connector,
            user_id=pending.user_id,
            conversation_id=pending.conversation_id,
        )

    async def _redeem(self, pending: PendingSignIn, code: str) -> dict[str, Any]:
        return await self._client.token(
            pending.metadata.token_endpoint,
            {
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": pending.redirect_uri,
                **({"code_verifier": pending.verifier} if pending.pkce else {}),
                **({"resource": pending.metadata.resource} if pending.metadata.resource else {}),
            },
            pending.client_id,
            pending.client_secret,
            pending.auth_method,
        )

    async def sign_out(self, name: str, user_id: str | None) -> None:
        """Forgets a sign-in: `user_id`'s own, or the shared one for None."""
        await self._tokens.delete(name, user_id)

    async def renew_due(self) -> None:
        """Renews every token that expires soon. A failed renewal is logged and
        tried again; once the token has expired, turns go without it and the agent
        offers a sign-in link instead (`SignInLinks`). Every account's sign-in is
        renewed, shared and per user alike, but only of an enabled connector: one
        switched off is left alone until it is switched on again. An expired one the
        server refuses is not asked for again until its credentials change."""
        for token in self._tokens.all():
            if not self._due(token):
                continue
            if not self._connectors.is_enabled(token.connector):
                continue
            token = self._with_current_client(token)
            attempt = self._fingerprint(token)
            if self._refused.get(token.id) == attempt:
                continue
            try:
                data = await self._renew(token)
            except OAuthError as exc:
                if self._tokens.expired(token):  # said once at length; now only that it waits
                    log.warning("the sign-in of connector %s has expired: %s", token.id, exc)
                    if exc.refused:
                        self._refused[token.id] = attempt
                        log.warning(
                            "not renewing %s again until it is signed in again or its "
                            "client secret changes",
                            token.id,
                        )
                else:
                    log.exception("could not renew the sign-in of connector %s", token.id)
                continue
            self._refused.pop(token.id, None)
            await self._store_renewed(token, data)

    async def fresh(self, name: str, user_id: str, force: bool = False) -> ConnectorToken | None:
        """A user's sign-in to the connector, renewed first when it expires within
        `FRESH_AHEAD` (or when `force`, after the service refused it), for work that
        runs without a turn (a storage's sync). Also for a switched-off connector: the
        sync reads with it, it starts no server. None when there is no sign-in, or it
        has expired and cannot be renewed."""
        token = self._tokens.of_user(name, user_id)
        if token is None:
            return None
        soon = token.expires_at is not None and token.expires_at <= self._clock.now() + FRESH_AHEAD
        if (force or soon) and token.refresh_token:
            token = self._with_current_client(token)
            try:
                token = await self._store_renewed(token, await self._renew(token))
            except OAuthError as exc:
                log.warning("could not renew the sign-in of connector %s: %s", token.id, exc)
        return None if self._tokens.expired(token) else token

    async def _store_renewed(self, token: ConnectorToken, data: dict[str, Any]) -> ConnectorToken:
        fields = self._token_fields(data)
        fields.setdefault("refresh_token", token.refresh_token)  # not every server rotates it
        renewed = token.model_copy(update=fields)
        await self._tokens.put(renewed)
        log.info("renewed the sign-in of connector %s%s", token.id, self._note(data))
        return renewed

    def _due(self, token: ConnectorToken) -> bool:
        """Whether `token` is to be renewed now: `RENEW_BEFORE` ahead, but at most
        halfway through its lifetime, so a short-lived one is not renewed on every
        round."""
        if not token.refresh_token or token.expires_at is None:
            return False
        ahead = RENEW_AT_LEAST
        if token.issued_at is not None:
            ahead = max(ahead, min(RENEW_BEFORE, (token.expires_at - token.issued_at) / 2))
        return token.expires_at <= self._clock.now() + ahead

    def _with_current_client(self, token: ConnectorToken) -> ConnectorToken:
        """The token with the secret its connector's `oauth:` client has now, so a new
        client secret needs no new sign-in. Only for the same client: a refresh token
        belongs to the client it was issued to."""
        if token.by_connector:
            return token
        configured = self._connectors.oauth_of(token.connector)
        if configured is None or configured.client_id != token.client_id:
            return token
        return token.model_copy(
            update={
                "client_secret": configured.client_secret,
                "auth_method": configured.auth_method,
            }
        )

    @staticmethod
    def _fingerprint(token: ConnectorToken) -> str:
        sent = "\0".join([token.client_id, token.client_secret or "", token.refresh_token or ""])
        return hashlib.sha256(sent.encode()).hexdigest()

    async def _renew(self, token: ConnectorToken) -> dict[str, Any]:
        assert token.refresh_token is not None
        if token.by_connector:
            return await self._code_sign_in.renew(token.connector, token.refresh_token)
        return await self._client.token(
            token.token_endpoint,
            {
                "grant_type": "refresh_token",
                "refresh_token": token.refresh_token,
                **({"resource": token.resource} if token.resource else {}),
            },
            token.client_id,
            token.client_secret,
            token.auth_method,
        )

    @staticmethod
    def _note(data: dict[str, Any]) -> str:
        """What a code connector that signs in itself says about a renewal (`note`,
        e.g. that it opened a new session), for the log: one line, cut short."""
        note = data.get("note")
        if not isinstance(note, str) or not note.strip():
            return ""
        return f": {' '.join(note.split())[:NOTE_LENGTH]}"

    def _token_fields(self, data: dict[str, Any]) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "access_token": data["access_token"],
            "issued_at": self._clock.now(),
        }
        if data.get("refresh_token"):
            fields["refresh_token"] = data["refresh_token"]
        if isinstance(data.get("expires_in"), int | float):
            fields["expires_at"] = self._clock.now() + timedelta(seconds=data["expires_in"])
        account = ConnectorAccountReader.read(data)
        if account is not None:  # a renewal without one keeps the one there is
            fields["account"] = account
        return fields

    def _drop_stale(self) -> None:
        cutoff = self._clock.now() - PENDING_FOR
        for state in [s for s, p in self._pending.items() if p.started_at < cutoff]:
            del self._pending[state]
