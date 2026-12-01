import base64
import binascii
import json
from typing import Any

from aios.entities.connectors.connector_account import ConnectorAccount

MAX_DETAILS = 6
MAX_LABEL = 40
MAX_VALUE = 120


class ConnectorAccountReader:
    """Finds who signed in from a sign-in's answer: the `account` a code connector
    that signs in itself names (`{"name", "details"}`), else the claims of an
    OpenID Connect `id_token` (Microsoft sends one when `openid` is asked for).

    The id_token is decoded, not verified: it came straight from the token
    endpoint over TLS, and what is read from it is only shown, never trusted. Values
    are cut short and anything that is not text is left out."""

    @classmethod
    def read(cls, answer: dict[str, Any]) -> ConnectorAccount | None:
        named = answer.get("account")
        if isinstance(named, dict):
            return cls._named(named)
        token = answer.get("id_token")
        return cls._from_id_token(token) if isinstance(token, str) else None

    @classmethod
    def _named(cls, named: dict[str, Any]) -> ConnectorAccount | None:
        name = named.get("name")
        if not isinstance(name, str) or not name.strip():
            return None
        raw = named.get("details")
        details = raw if isinstance(raw, dict) else {}
        return cls._account(name, details)

    @classmethod
    def _from_id_token(cls, token: str) -> ConnectorAccount | None:
        parts = token.split(".")
        if len(parts) != 3:
            return None
        try:
            padded = parts[1] + "=" * (-len(parts[1]) % 4)
            claims = json.loads(base64.urlsafe_b64decode(padded))
        except (binascii.Error, ValueError):
            return None
        if not isinstance(claims, dict):
            return None
        email = next(
            (
                claims[k]
                for k in ("email", "preferred_username", "upn")
                if isinstance(claims.get(k), str)
            ),
            None,
        )
        name = claims.get("name") if isinstance(claims.get("name"), str) else email
        if not name:
            return None
        return cls._account(name, {"Email": email} if email and email != name else {})

    @staticmethod
    def _account(name: str, details: dict[Any, Any]) -> ConnectorAccount:
        kept = {
            str(label)[:MAX_LABEL]: value.strip()[:MAX_VALUE]
            for label, value in details.items()
            if isinstance(label, str) and isinstance(value, str) and value.strip()
        }
        return ConnectorAccount(
            name=name.strip()[:MAX_VALUE], details=dict(list(kept.items())[:MAX_DETAILS])
        )
