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

    @abstractmethod
    def matches(self, url: str) -> bool:
        """Whether `url`, a folder as a person opens it, is one of its."""

    @abstractmethod
    async def list(self, url: str, token: str) -> RemoteListing:
        """Every file below the folder, in all its subfolders."""

    @abstractmethod
    async def download(self, file: RemoteFile, token: str, limit: int) -> bytes:
        """The file's bytes, at most `limit` of them."""
