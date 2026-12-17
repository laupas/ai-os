from dependency_injector import containers, providers

from aios.store.builtin_source import BuiltinSource
from aios.store.builtin_sync import BuiltinSync
from aios.store.owner_store_update_notifier import OwnerStoreUpdateNotifier
from aios.store.store_installer import StoreInstaller
from aios.store.store_installs import StoreInstalls
from aios.store.store_merge import StoreMerge
from aios.store.store_source_reader import StoreSourceReader
from aios.store.store_sources import StoreSources
from aios.store.store_update_check import StoreUpdateCheck
from aios.store.store_update_state_file import StoreUpdateStateFile
from aios.store.store_update_watch import StoreUpdateWatch
from aios.store.store_updater import StoreUpdater
from aios.store.text_merge import TextMerge
from aios.variables.variable_field_state import VariableFieldState


class StoreContainer(containers.DeclarativeContainer):
    """The Store: sources to install agents, skills, connectors and triggers from."""

    root = providers.Dependency()  # where the sources are checked out
    builtin_root = providers.Dependency()  # ai-os's own agents, in the image
    sources = providers.Dependency()  # a getter: the sources in aios.yaml now
    config_store = providers.Dependency()
    agents = providers.Dependency()
    skills = providers.Dependency()
    connectors = providers.Dependency()
    triggers = providers.Dependency()
    workflows = providers.Dependency(default=None)
    variables = providers.Dependency()
    ids = providers.Dependency()
    clock = providers.Dependency()
    secrets = providers.Dependency(default=None)
    resolver = providers.Dependency()
    users = providers.Dependency()
    channels = providers.Dependency()
    updates_file = providers.Dependency()  # the scheduled check's state
    updates_config = providers.Dependency()  # a getter: `store_updates` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now
    icons = providers.Dependency()  # a getter: `icons` in aios.yaml as it is now
    collections = providers.Dependency(default=None)  # those `permissions` may set

    reader = providers.Singleton(StoreSourceReader)
    builtin = providers.Singleton(BuiltinSource, root=builtin_root, reader=reader)
    catalog = providers.Singleton(
        StoreSources, root=root, sources=sources, reader=reader, builtin=builtin
    )
    installs = providers.Singleton(StoreInstalls, config_store=config_store, clock=clock)
    installer = providers.Singleton(
        StoreInstaller,
        config_store=config_store,
        agents=agents,
        skills=skills,
        connectors=connectors,
        triggers=triggers,
        variables=variables,
        ids=ids,
        clock=clock,
        installs=installs,
        secrets=secrets,
        collections=collections,
        workflows=workflows,
    )
    updater = providers.Singleton(
        StoreUpdater,
        sources=catalog,
        installer=installer,
        merge=providers.Singleton(StoreMerge, text=providers.Singleton(TextMerge)),
    )
    # A startup step: ai-os's own agents as this version ships them.
    builtin_sync = providers.Singleton(
        BuiltinSync,
        builtin=builtin,
        installer=installer,
        updater=updater,
        config_store=config_store,
        sources=providers.Callable(lambda get: lambda: [s.url for s in get()], sources),
    )
    watch = providers.Singleton(
        StoreUpdateWatch,
        sources=catalog,
        check=providers.Singleton(StoreUpdateCheck, installer=installer),
        updater=updater,
        fields=providers.Singleton(VariableFieldState, resolver=resolver),
        notifier=providers.Singleton(OwnerStoreUpdateNotifier, users=users, channels=channels),
        state=providers.Singleton(StoreUpdateStateFile, path=updates_file),
        clock=clock,
        config=updates_config,
        timezone=timezone,
        icons=icons,
    )
