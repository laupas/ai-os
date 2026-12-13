import asyncio
import subprocess
from typing import Any

from pydantic import ValidationError

from aios.connectors.code_connector_authorization import CodeConnectorAuthorization
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.oauth_error import OAuthError


class CodeConnectorSignIn:
    """The sign-in of a code connector that signs its users in itself
    (`sign_in: true` in its manifest), for a service that redeems its identity
    provider's code on its own, so there is no token endpoint for ai-os to call.

    ai-os keeps everything else: it sends the browser, checks the single-use state
    on its return, stores the tokens encrypted for the user who started it, and
    renews them. The server only answers, each time started on its own with the
    connector's settings and variables and JSON on stdin:

    - `sign-in start` `{"redirect_uri"}`: a `CodeConnectorAuthorization`.
    - `sign-in finish` `{"code", "redirect_uri", "code_verifier"}`, and
      `sign-in refresh` `{"refresh_token"}`: `{"access_token", "refresh_token",
      "expires_in"}`, the last two optional, or exit non-zero with the reason on
      stderr (never a token or a code). A renewal may add `note`, a short line
      for the log (e.g. that the service had ended the session and a new one was
      opened); never a token.
    """

    def __init__(self, catalog: ConnectorCatalog) -> None:
        self._catalog = catalog

    def applies(self, name: str) -> bool:
        connector = self._catalog.get(name)
        return connector is not None and self._catalog.signs_itself_in(connector)

    async def authorization(self, name: str, redirect_uri: str) -> CodeConnectorAuthorization:
        answer = await self._step(name, "start", {"redirect_uri": redirect_uri})
        try:
            return CodeConnectorAuthorization.model_validate(answer)
        except ValidationError as exc:
            raise OAuthError(f"{name} did not say where to sign in: {exc}") from exc

    async def redeem(self, name: str, code: str, redirect_uri: str, verifier: str) -> dict:
        payload = {"code": code, "redirect_uri": redirect_uri, "code_verifier": verifier}
        return self._tokens(name, await self._step(name, "finish", payload))

    async def renew(self, name: str, refresh_token: str) -> dict:
        answer = await self._step(name, "refresh", {"refresh_token": refresh_token})
        return self._tokens(name, answer)

    async def _step(self, name: str, step: str, payload: dict[str, Any]) -> dict:
        code = self._catalog.code
        config = self._catalog.launch_config(name)
        if code is None or config is None or not self.applies(name):
            raise OAuthError(f"{name} does not sign its users in itself")
        try:
            return await asyncio.to_thread(code.sign_in, config, step, payload)
        except subprocess.TimeoutExpired as exc:
            raise OAuthError(f"{name} did not answer the sign-in in time") from exc
        except (RuntimeError, ValueError) as exc:
            raise OAuthError(f"{name} could not sign in: {exc}") from exc

    @staticmethod
    def _tokens(name: str, answer: dict) -> dict:
        if not isinstance(answer.get("access_token"), str) or not answer["access_token"]:
            raise OAuthError(f"{name} answered without an access token")
        return answer
