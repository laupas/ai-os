from urllib.parse import quote


class StorageLinks:
    """Where a person opens a file of a storage: the console's Storage page, under
    `web.public_url`. None without a public address."""

    def __init__(self, public_url: str | None) -> None:
        self._public_url = public_url

    def of(self, storage: str, path: str) -> str | None:
        if not self._public_url:
            return None
        return f"{self._public_url.rstrip('/')}/#/storage/{storage}?path={quote(path)}"
