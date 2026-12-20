import base64
from urllib.parse import quote, urlsplit

from aios.common.safe_file_name import SafeFileName
from aios.storages.storage_path import MAX_DEPTH
from aios.storages.sync.provider_http import ProviderHttp
from aios.storages.sync.remote_file import RemoteFile
from aios.storages.sync.remote_listing import RemoteListing
from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.sync_provider import SyncProvider

GRAPH = "https://graph.microsoft.com/v1.0"
MAX_FILES = 20_000
SELECT = "id,name,size,cTag,eTag,file,folder,package,webUrl"


class GraphSyncProvider(SyncProvider):
    """A SharePoint or OneDrive folder through Microsoft Graph. The folder's address
    is resolved as a sharing link (`/shares/u!…/driveItem`), which takes any folder
    address its user can open; its files are then listed page by page."""

    def __init__(self, base: str = GRAPH) -> None:
        self._base = base.rstrip("/")
        self._http = ProviderHttp((urlsplit(self._base).netloc,))

    @property
    def label(self) -> str:
        return "SharePoint"

    @property
    def token_hosts(self) -> tuple[str, ...]:
        return ("login.microsoftonline.com",)

    PREFIXES = ("https://graph.microsoft.com/",)

    @property
    def scope_sets(self) -> tuple[frozenset[str], ...]:
        return tuple(
            frozenset({s})
            for s in (
                "files.read.all",
                "files.readwrite.all",
                "sites.read.all",
                "sites.readwrite.all",
                "files.read",
                "files.readwrite",
            )
        )

    def matches(self, url: str) -> bool:
        host = urlsplit(url).netloc.lower()
        return host.endswith(".sharepoint.com") or host in ("onedrive.live.com", "1drv.ms")

    async def list(self, url: str, token: str) -> RemoteListing:
        share = "u!" + base64.urlsafe_b64encode(url.encode()).decode().rstrip("=")
        root = await self._http.json(f"{self._base}/shares/{share}/driveItem", token)
        if "folder" not in root:
            raise StorageSyncError("the address is not a folder")
        drive = str(root.get("parentReference", {}).get("driveId") or "")
        if not drive:
            raise StorageSyncError("the folder's drive is not known")
        listing = RemoteListing()
        await self._walk(drive, str(root["id"]), "", token, listing, 1)
        return listing

    async def download(self, file: RemoteFile, token: str, limit: int) -> bytes:
        return await self._http.bytes(file.download, token, limit)

    async def _walk(
        self, drive: str, item: str, prefix: str, token: str, listing: RemoteListing, depth: int
    ) -> None:
        children = (
            f"{self._base}/drives/{quote(drive, safe='')}/items/{quote(item, safe='')}/children"
        )
        url = f"{children}?$select={SELECT}&$top=200"
        while url:
            page = await self._http.json(url, token)
            for child in page.get("value", []):
                await self._take(drive, child, prefix, token, listing, depth)
                if len(listing.files) >= MAX_FILES:
                    listing.skipped.append(f"more than {MAX_FILES} files: the rest left out")
                    return
            url = str(page.get("@odata.nextLink") or "")
            if url and not self._http.allowed(url):
                raise StorageSyncError("a next page pointed away from Microsoft Graph")

    def _item(self, drive: str, item: str) -> str:
        return f"{self._base}/drives/{quote(drive, safe='')}/items/{quote(item, safe='')}"

    def _content(self, drive: str, item: str) -> str:
        return f"{self._item(drive, item)}/content"

    async def _take(
        self, drive: str, child: dict, prefix: str, token: str, listing: RemoteListing, depth: int
    ) -> None:
        name = str(child.get("name", ""))
        path = f"{prefix}{name}"
        try:
            SafeFileName.checked(name)
        except ValueError:
            listing.skipped.append(f"{path}: not a name a storage takes")
            return
        if "folder" in child:
            if depth >= MAX_DEPTH:
                listing.skipped.append(f"{path}: deeper than {MAX_DEPTH - 1} folders")
                return
            await self._walk(drive, str(child["id"]), path + "/", token, listing, depth + 1)
        elif "file" in child:
            listing.files.append(
                RemoteFile(
                    path=path,
                    remote_id=str(child["id"]),
                    version=str(child.get("cTag") or child.get("eTag") or ""),
                    size=int(child.get("size") or 0),
                    web_url=child.get("webUrl"),
                    download=self._content(drive, str(child["id"])),
                )
            )
        else:
            listing.skipped.append(f"{path}: not a file (a OneNote notebook or the like)")
