from dependency_injector import containers, providers

from aios.storages.sync.connector_token_source import ConnectorTokenSource
from aios.storages.sync.drive_sync_provider import DriveSyncProvider
from aios.storages.sync.graph_sync_provider import GraphSyncProvider
from aios.storages.sync.storage_sync import StorageSync
from aios.storages.sync.sync_providers import SyncProviders
from aios.storages.sync.sync_state_file import SyncStateFile


class StorageSyncContainer(containers.DeclarativeContainer):
    """Mirroring a SharePoint or Google Drive folder into a storage with a connector's
    sign-in. A new service is a `SyncProvider` in `providers`. Its own container
    because it needs the connectors, which come after the storages."""

    storages = providers.Dependency()
    files = providers.Dependency()  # `StorageFiles`
    paths = providers.Dependency()  # `StoragePaths`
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
        StorageSync,
        storages=storages,
        files=files,
        providers=providers_,
        tokens=tokens,
        state=state,
        authorizer=authorizer,
        clock=clock,
    )
