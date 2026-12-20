from aios.storages.sync.drive_sync_provider import DriveSyncProvider
from aios.storages.sync.graph_sync_provider import GraphSyncProvider

GMAIL = ["https://www.googleapis.com/auth/gmail.readonly", "openid", "email"]
DRIVE = ["https://www.googleapis.com/auth/drive.readonly", "openid", "email"]


def test_only_a_sign_in_that_reads_files_reads_a_drive_folder() -> None:
    drive = DriveSyncProvider()
    assert not drive.reads_with(GMAIL)
    assert drive.reads_with(DRIVE)
    assert drive.reads_with(["https://www.googleapis.com/auth/drive"])


def test_sharepoint_needs_files_or_sites_not_mail() -> None:
    graph = GraphSyncProvider()
    assert not graph.reads_with(["User.Read", "Mail.ReadWrite", "Calendars.ReadWrite"])
    assert graph.reads_with(["User.Read", "Files.Read.All"])
    assert graph.reads_with(["https://graph.microsoft.com/Sites.ReadWrite.All"])
    assert graph.reads_with(["https://graph.microsoft.com/.default"])


def test_a_connector_that_names_no_scopes_is_taken_at_its_word() -> None:
    assert DriveSyncProvider().reads_with([])
