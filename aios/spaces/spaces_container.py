from dependency_injector import containers, providers

from aios.spaces.space_access import SpaceAccess
from aios.spaces.space_data_remover import SpaceDataRemover
from aios.spaces.space_files import SpaceFiles
from aios.spaces.space_reader import SpaceReader


class SpacesContainer(containers.DeclarativeContainer):
    """Spaces: the folders of files people and agents keep, who may use which, and
    reading them as text. `paths`, `links` and the document readers (`extractors`)
    are shared with knowledge, which indexes what the spaces hold; whatever must
    hear of a change (knowledge indexing) is a `SpaceListener` in `listeners`."""

    spaces = providers.Dependency()
    conversations = providers.Dependency()
    audience = providers.Dependency()
    clock = providers.Dependency()
    config = providers.Dependency()  # a getter: `spaces` in aios.yaml now
    paths = providers.Dependency()  # `SpacePaths`
    extractors = providers.Dependency()  # `ExtractorRegistry`
    listeners = providers.Dependency(default=[])

    files = providers.Singleton(
        SpaceFiles,
        spaces=spaces,
        paths=paths,
        clock=clock,
        config=config,
        listeners=listeners,
    )
    access = providers.Singleton(
        SpaceAccess, spaces=spaces, conversations=conversations, audience=audience
    )
    reader = providers.Singleton(SpaceReader, files=files, extractors=extractors)
    remover = providers.Singleton(SpaceDataRemover, paths=paths)
