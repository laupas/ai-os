from pathlib import Path

from aios.entities.spaces.space_sync_source import SpaceSyncSource
from aios.spaces.sync.drive_sync_provider import DriveSyncProvider
from aios.spaces.sync.graph_sync_provider import GraphSyncProvider
from aios.spaces.sync.space_sync import SpaceSync
from aios.spaces.sync.sync_providers import SyncProviders
from aios.spaces.sync.sync_state_file import SyncStateFile
from aios.users.permission_audience import PermissionAudience
from tests.fakes.world import World
from tests.spaces.space_world import SpaceWorld
from tests.spaces.sync.fake_drive import FakeDrive
from tests.spaces.sync.fake_graph import FOLDER_URL, FakeGraph
from tests.spaces.sync.fake_token_source import FakeTokenSource


class SyncWorld:
    """Spaces (Alice an administrator, Bob not) with `SpaceSync` against a fake
    Graph and a fake Drive; the space `qms` mirrors the fake SharePoint folder."""

    def __init__(self, tmp_path: Path) -> None:
        self.world = World()
        w = self.world
        self.spaces = SpaceWorld(
            tmp_path / "data", w.store, w.conversations, PermissionAudience(w.authorizer), w.clock
        )
        self.graph = FakeGraph()
        self.drive = FakeDrive()
        self.tokens = FakeTokenSource()
        self.state = SyncStateFile(self.spaces.paths)
        self.sync: SpaceSync  # once the fake services listen, in `__aenter__`

    async def __aenter__(self) -> "SyncWorld":
        await self.world.setup()
        await self.graph.server.start_server()
        await self.drive.server.start_server()
        self.sync = SpaceSync(
            self.spaces.spaces,
            self.spaces.files,
            SyncProviders([GraphSyncProvider(self.graph.base), DriveSyncProvider(self.drive.base)]),
            self.tokens,  # type: ignore[arg-type]
            self.state,
            self.world.authorizer,
            self.world.clock,
        )
        await self.spaces.space("qms", sync=SpaceSyncSource(connector="sharepoint", url=FOLDER_URL))
        return self

    @staticmethod
    def graph_url() -> str:
        return FOLDER_URL

    async def __aexit__(self, *_: object) -> None:
        await self.graph.server.close()
        await self.drive.server.close()
