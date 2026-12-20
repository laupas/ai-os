from abc import ABC, abstractmethod

from aios.storages.sync.remote_file import RemoteFile
from aios.storages.sync.remote_listing import RemoteListing


class SyncProvider(ABC):
    """A file service a storage can mirror a folder of. A new one is a class here and
    an entry in `SyncProviders`."""

    @property
    @abstractmethod
    def label(self) -> str:
        """Its name for people, e.g. SharePoint."""

    @property
    @abstractmethod
    def token_hosts(self) -> tuple[str, ...]:
        """The hosts of the sign-in services whose tokens it takes: a connector
        signing in elsewhere cannot read it."""

    @property
    @abstractmethod
    def scope_sets(self) -> tuple[frozenset[str], ...]:
        """The OAuth scopes that read its folders, as alternatives: a connector reads
        it when every scope of one set is among its own (`reads_with`). Written
        short, lower case, without the service's prefix."""

    PREFIXES: tuple[str, ...] = ()
    """What `scope_sets` leave out of a scope as configured, e.g. Google's
    `https://www.googleapis.com/auth/`."""

    def reads_with(self, scopes: list[str]) -> bool:
        """Whether a connector asking for `scopes` may read its folders. A connector
        that names no scopes is taken at its word: its service decides."""
        if not scopes:
            return True
        held = {self._short(s) for s in scopes}
        if ".default" in held:
            return True
        return any(wanted <= held for wanted in self.scope_sets)

    def _short(self, scope: str) -> str:
        short = scope.strip().lower()
        for prefix in self.PREFIXES:
            if short.startswith(prefix):
                return short[len(prefix) :]
        return short

    @abstractmethod
    def matches(self, url: str) -> bool:
        """Whether `url`, a folder as a person opens it, is one of its."""

    @abstractmethod
    async def list(self, url: str, token: str) -> RemoteListing:
        """Every file below the folder, in all its subfolders."""

    @abstractmethod
    async def download(self, file: RemoteFile, token: str, limit: int) -> bytes:
        """The file's bytes, at most `limit` of them."""
