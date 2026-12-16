from dependency_injector import containers, providers

from aios.spaces.sync.connector_token_source import ConnectorTokenSource
from aios.spaces.sync.drive_sync_provider import DriveSyncProvider
from aios.spaces.sync.graph_sync_provider import GraphSyncProvider
from aios.spaces.sync.space_sync import SpaceSync
from aios.spaces.sync.sync_providers import SyncProviders
from aios.spaces.sync.sync_state_file import SyncStateFile


class SpaceSyncContainer(containers.DeclarativeContainer):
    """Mirroring a SharePoint or Google Drive folder into a space with a connector's
    sign-in. A new service is a `SyncProvider` in `providers`. Its own container
    because it needs the connectors, which come after the spaces."""

    spaces = providers.Dependency()
    files = providers.Dependency()  # `SpaceFiles`
    paths = providers.Dependency()  # `SpacePaths`
    connectors = providers.Dependency()  # `ConnectorCatalog`
    connector_authorizer = providers.Dependency()
    authorizer = providers.Dependency()
    clock = providers.Dependency()

    providers_ = providers.Singleton(
        SyncProviders,
        providers=providers.List(
            providers.Singleton(GraphSyncProvider), providers.Singleton(DriveSyncProvider)
        ),
    )
    tokens = providers.Singleton(
        ConnectorTokenSource, connectors=connectors, authorizer=connector_authorizer
    )
    state = providers.Singleton(SyncStateFile, paths=paths)
    sync = providers.Singleton(
        SpaceSync,
        spaces=spaces,
        files=files,
        providers=providers_,
        tokens=tokens,
        state=state,
        authorizer=authorizer,
        clock=clock,
    )
