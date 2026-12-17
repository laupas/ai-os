from dependency_injector import containers, providers

from aios.storages.storage_access import StorageAccess
from aios.storages.storage_data_remover import StorageDataRemover
from aios.storages.storage_files import StorageFiles
from aios.storages.storage_reader import StorageReader


class StoragesContainer(containers.DeclarativeContainer):
    """Storages: the folders of files people and agents keep, who may use which, and
    reading them as text. `paths`, `links` and the document readers (`extractors`)
    are shared with knowledge, which indexes what the storages hold; whatever must
    hear of a change (knowledge indexing) is a `StorageListener` in `listeners`."""

    storages = providers.Dependency()
    conversations = providers.Dependency()
    audience = providers.Dependency()
    clock = providers.Dependency()
    config = providers.Dependency()  # a getter: `storages` in aios.yaml now
    paths = providers.Dependency()  # `StoragePaths`
    extractors = providers.Dependency()  # `ExtractorRegistry`
    listeners = providers.Dependency(default=[])

    files = providers.Singleton(
        StorageFiles,
        storages=storages,
        paths=paths,
        clock=clock,
        config=config,
        listeners=listeners,
    )
    access = providers.Singleton(
        StorageAccess, storages=storages, conversations=conversations, audience=audience
    )
    reader = providers.Singleton(StorageReader, files=files, extractors=extractors)
    remover = providers.Singleton(StorageDataRemover, paths=paths)
