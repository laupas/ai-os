import asyncio
import json
import logging
from typing import Any
from urllib.parse import urljoin, urlsplit

import aiohttp

from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.token_rejected import TokenRejected

log = logging.getLogger(__name__)

TIMEOUT = aiohttp.ClientTimeout(total=300, sock_read=60)
RETRIES = 3
MAX_WAIT = 30.0
CHUNK = 256 * 1024


class ProviderHttp:
    """Calls a file service with a sign-in's token. The token goes only to the hosts
    the service was made with, never along a redirect or a next-page link elsewhere.
    429 and 503 wait for `Retry-After` (at most `MAX_WAIT` seconds) and are tried
    again up to `RETRIES` times; 401 is `TokenRejected`."""

    def __init__(self, hosts: tuple[str, ...]) -> None:
        self._hosts = hosts

    def allowed(self, url: str) -> bool:
        parts = urlsplit(url)
        return parts.scheme in ("https", "http") and parts.netloc in self._hosts

    async def json(self, url: str, token: str) -> dict[str, Any]:
        return self._json(url, await self._get(url, token))

    async def bytes(self, url: str, token: str, limit: int) -> bytes:
        """The body of `url`; a redirect (Graph's download address, signed in itself)
        is followed without the token."""
        async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
            for _ in range(RETRIES + 1):
                async with session.get(
                    self._checked(url), headers=self._auth(token), allow_redirects=False
                ) as response:
                    if response.status in (301, 302, 303, 307, 308):
                        location = urljoin(url, response.headers.get("Location", ""))
                        return await self._plain(session, location, limit)
                    wait = await self._outcome(url, response)
                    if wait is None:
                        return await self._read(response, limit)
                await asyncio.sleep(wait)
        raise StorageSyncError(f"{self._short(url)}: still throttled after {RETRIES} tries")

    async def _get(self, url: str, token: str) -> bytes:
        async with aiohttp.ClientSession(timeout=TIMEOUT) as session:
            for _ in range(RETRIES + 1):
                async with session.get(
                    self._checked(url), headers=self._auth(token), allow_redirects=False
                ) as response:
                    wait = await self._outcome(url, response)
                    if wait is None:
                        return await response.read()
                await asyncio.sleep(wait)
        raise StorageSyncError(f"{self._short(url)}: still throttled after {RETRIES} tries")

    async def _plain(self, session: aiohttp.ClientSession, url: str, limit: int) -> bytes:
        if urlsplit(url).scheme != "https" and not self.allowed(url):
            raise StorageSyncError("the download address is not https")
        async with session.get(url, allow_redirects=True) as response:
            if response.status >= 300:
                raise StorageSyncError(f"the download answered {response.status}")
            return await self._read(response, limit)

    async def _outcome(self, url: str, response: aiohttp.ClientResponse) -> float | None:
        """None when the answer is to be read; seconds to wait before trying again."""
        if response.status == 401:
            raise TokenRejected(f"{self._short(url)}: the sign-in was refused")
        if response.status in (429, 503):
            try:
                wait = float(response.headers.get("Retry-After", "5"))
            except ValueError:
                wait = 5.0
            log.info("sync: %s throttled, waiting %.0f s", self._short(url), wait)
            return min(max(wait, 1.0), MAX_WAIT)
        if response.status == 403:
            text = (await response.text())[:300]
            raise StorageSyncError(
                f"{self._short(url)} refused access (403): the sign-in may not have granted "
                f"access to these files, or the folder is not shared with its account; sign "
                f"in to the connector again and allow file access. {text}"
            )
        if response.status >= 300:
            text = (await response.text())[:300]
            raise StorageSyncError(f"{self._short(url)} answered {response.status}: {text}")
        return None

    @staticmethod
    def _json(url: str, raw: bytes) -> dict[str, Any]:
        try:
            data = json.loads(raw)
        except ValueError as exc:
            raise StorageSyncError(f"{url}: not JSON") from exc
        if not isinstance(data, dict):
            raise StorageSyncError(f"{url}: not a JSON object")
        return data

    @staticmethod
    async def _read(response: aiohttp.ClientResponse, limit: int) -> bytes:
        data = bytearray()
        async for chunk in response.content.iter_chunked(CHUNK):
            data += chunk
            if len(data) > limit:
                raise StorageSyncError(f"larger than {limit // 1024**2} MB")
        return bytes(data)

    def _checked(self, url: str) -> str:
        if not self.allowed(url):
            raise StorageSyncError(f"refused to send the sign-in to {urlsplit(url).netloc}")
        return url

    @staticmethod
    def _auth(token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    @staticmethod
    def _short(url: str) -> str:
        parts = urlsplit(url)
        return f"{parts.netloc}{parts.path}"[:120]
