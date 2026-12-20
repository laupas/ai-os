import re
from urllib.parse import quote, urlencode, urlsplit

from aios.common.safe_file_name import SafeFileName
from aios.storages.storage_path import MAX_DEPTH
from aios.storages.sync.provider_http import ProviderHttp
from aios.storages.sync.remote_file import RemoteFile
from aios.storages.sync.remote_listing import RemoteListing
from aios.storages.sync.storage_sync_error import StorageSyncError
from aios.storages.sync.sync_provider import SyncProvider

DRIVE = "https://www.googleapis.com/drive/v3"
FOLDER = "application/vnd.google-apps.folder"
GOOGLE = "application/vnd.google-apps."
EXPORTS = {
    "application/vnd.google-apps.document": (
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".docx",
    ),
    "application/vnd.google-apps.spreadsheet": (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        ".xlsx",
    ),
    "application/vnd.google-apps.presentation": ("application/pdf", ".pdf"),
}
"""Google's own files have no bytes of their own: they are exported, Docs as Word,
Sheets as Excel, Slides as PDF."""
FOLDER_ID = re.compile(r"/folders/([A-Za-z0-9_-]+)")
FIELDS = "nextPageToken,files(id,name,mimeType,size,md5Checksum,version,webViewLink)"
MAX_FILES = 20_000


class DriveSyncProvider(SyncProvider):
    """A Google Drive folder, in My Drive or a shared drive, through the Drive API."""

    def __init__(self, base: str = DRIVE) -> None:
        self._base = base.rstrip("/")
        self._http = ProviderHttp((urlsplit(self._base).netloc,))

    @property
    def label(self) -> str:
        return "Google Drive"

    @property
    def token_hosts(self) -> tuple[str, ...]:
        return ("oauth2.googleapis.com", "accounts.google.com")

    PREFIXES = ("https://www.googleapis.com/auth/",)

    @property
    def scope_sets(self) -> tuple[frozenset[str], ...]:
        return (frozenset({"drive.readonly"}), frozenset({"drive"}))

    def matches(self, url: str) -> bool:
        parts = urlsplit(url)
        return parts.netloc.lower() == "drive.google.com" and bool(FOLDER_ID.search(parts.path))

    async def list(self, url: str, token: str) -> RemoteListing:
        found = FOLDER_ID.search(urlsplit(url).path)
        if found is None:
            raise StorageSyncError("the address names no Google Drive folder")
        listing = RemoteListing()
        await self._walk(found.group(1), "", token, listing, 1)
        return listing

    async def download(self, file: RemoteFile, token: str, limit: int) -> bytes:
        return await self._http.bytes(file.download, token, limit)

    async def _walk(
        self, folder: str, prefix: str, token: str, listing: RemoteListing, depth: int
    ) -> None:
        page_token = ""
        while True:
            query = {
                "q": f"'{folder}' in parents and trashed=false",
                "fields": FIELDS,
                "pageSize": "1000",
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
                **({"pageToken": page_token} if page_token else {}),
            }
            page = await self._http.json(f"{self._base}/files?{urlencode(query)}", token)
            for item in page.get("files", []):
                await self._take(item, prefix, token, listing, depth)
                if len(listing.files) >= MAX_FILES:
                    listing.skipped.append(f"more than {MAX_FILES} files: the rest left out")
                    return
            page_token = str(page.get("nextPageToken") or "")
            if not page_token:
                return

    async def _take(
        self, item: dict, prefix: str, token: str, listing: RemoteListing, depth: int
    ) -> None:
        mime = str(item.get("mimeType", ""))
        name = str(item.get("name", ""))
        file_id = str(item["id"])
        export = EXPORTS.get(mime)
        if export and not name.lower().endswith(export[1]):
            name += export[1]
        path = f"{prefix}{name}"
        try:
            SafeFileName.checked(name)
        except ValueError:
            listing.skipped.append(f"{path}: not a name a storage takes")
            return
        if mime == FOLDER:
            if depth >= MAX_DEPTH:
                listing.skipped.append(f"{path}: deeper than {MAX_DEPTH - 1} folders")
                return
            await self._walk(file_id, path + "/", token, listing, depth + 1)
            return
        if export is not None:
            download = (
                f"{self._base}/files/{quote(file_id)}/export?{urlencode({'mimeType': export[0]})}"
            )
            listing.files.append(
                RemoteFile(
                    path=path,
                    remote_id=file_id,
                    version=str(item.get("version") or ""),
                    web_url=item.get("webViewLink"),
                    download=download,
                )
            )
            return
        if mime.startswith(GOOGLE):
            listing.skipped.append(f"{path}: a Google file that cannot be exported ({mime})")
            return
        listing.files.append(
            RemoteFile(
                path=path,
                remote_id=file_id,
                version=str(item.get("md5Checksum") or item.get("version") or ""),
                size=int(item.get("size") or 0),
                web_url=item.get("webViewLink"),
                download=f"{self._base}/files/{quote(file_id)}?alt=media&supportsAllDrives=true",
            )
        )
