from dependency_injector import containers, providers

from aios.store.owner_store_update_notifier import OwnerStoreUpdateNotifier
from aios.updates.aios_update_state_file import AiosUpdateStateFile
from aios.updates.aios_update_watch import AiosUpdateWatch
from aios.updates.github_release_source import GitHubReleaseSource


class UpdatesContainer(containers.DeclarativeContainer):
    """The check for a newer version of ai-os itself."""

    users = providers.Dependency()
    channels = providers.Dependency()
    clock = providers.Dependency()
    state_file = providers.Dependency()  # the check's state
    config = providers.Dependency()  # a getter: `aios_updates` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now
    current = providers.Dependency()  # the version running here
    icons = providers.Dependency()  # a getter: `icons` in aios.yaml as it is now

    watch = providers.Singleton(
        AiosUpdateWatch,
        source=providers.Singleton(GitHubReleaseSource),
        notifier=providers.Singleton(OwnerStoreUpdateNotifier, users=users, channels=channels),
        state=providers.Singleton(AiosUpdateStateFile, path=state_file),
        clock=clock,
        config=config,
        timezone=timezone,
        current=current,
        icons=icons,
    )
