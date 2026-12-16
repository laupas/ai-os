from pathlib import Path

from aios.entities.storages.storage_sync_source import StorageSyncSource
from aios.storages.sync.drive_sync_provider import DriveSyncProvider
from aios.storages.sync.graph_sync_provider import GraphSyncProvider
from aios.storages.sync.storage_sync import StorageSync
from aios.storages.sync.sync_providers import SyncProviders
from aios.storages.sync.sync_state_file import SyncStateFile
from aios.users.permission_audience import PermissionAudience
from tests.fakes.world import World
from tests.storages.storage_world import StorageWorld
from tests.storages.sync.fake_drive import FakeDrive
from tests.storages.sync.fake_graph import FOLDER_URL, FakeGraph
from tests.storages.sync.fake_token_source import FakeTokenSource


class SyncWorld:
    """Storages (Alice an administrator, Bob not) with `StorageSync` against a fake
    Graph and a fake Drive; the storage `qms` mirrors the fake SharePoint folder."""

    def __init__(self, tmp_path: Path) -> None:
        self.world = World()
        w = self.world
        self.storages = StorageWorld(
            tmp_path / "data", w.store, w.conversations, PermissionAudience(w.authorizer), w.clock
        )
        self.graph = FakeGraph()
        self.drive = FakeDrive()
        self.tokens = FakeTokenSource()
        self.state = SyncStateFile(self.storages.paths)
        self.sync: StorageSync  # once the fake services listen, in `__aenter__`

    async def __aenter__(self) -> "SyncWorld":
        await self.world.setup()
        await self.graph.server.start_server()
        await self.drive.server.start_server()
        self.sync = StorageSync(
            self.storages.storages,
            self.storages.files,
            SyncProviders([GraphSyncProvider(self.graph.base), DriveSyncProvider(self.drive.base)]),
            self.tokens,  # type: ignore[arg-type]
            self.state,
            self.world.authorizer,
            self.world.clock,
        )
        await self.storages.storage(
            "qms", sync=StorageSyncSource(connector="sharepoint", url=FOLDER_URL)
        )
        return self

    @staticmethod
    def graph_url() -> str:
        return FOLDER_URL

    async def __aexit__(self, *_: object) -> None:
        await self.graph.server.close()
        await self.drive.server.close()
