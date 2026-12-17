from pydantic import BaseModel, Field


class StorageSyncSource(BaseModel):
    """The folder a storage mirrors, one way: a SharePoint or OneDrive folder (Microsoft
    Graph) or a Google Drive folder, read with a connector's sign-in. Which service
    follows from `url` (`SyncProviders`)."""

    connector: str
    """The connector whose sign-in reads it, e.g. `sharepoint` or `google-drive`."""
    url: str = Field(min_length=1, max_length=2000)
    """The folder as a person opens it in the browser."""
    include: list[str] = Field(default_factory=lambda: ["**/*"])
    """Glob patterns relative to the folder (`**` for any folders); others are left out."""
