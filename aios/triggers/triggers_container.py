from dependency_injector import containers, providers

from aios.conversations.thread_opener import ThreadOpener
from aios.triggers.quiet_trigger_run import QuietTriggerRun
from aios.triggers.trigger_loop import TriggerLoop
from aios.triggers.trigger_run_log import TriggerRunLog
from aios.triggers.trigger_runner import TriggerRunner
from aios.triggers.trigger_timing import TriggerTiming
from aios.workflows.run_places import RunPlaces


class TriggersContainer(containers.DeclarativeContainer):
    triggers = providers.Dependency()
    runs = providers.Dependency()  # the trigger-runs collection
    conversations = providers.Dependency()
    resolver = providers.Dependency()
    deleter = providers.Dependency()
    delivery = providers.Dependency()
    verdicts = providers.Dependency()  # `QuietVerdicts`, shared with `nothing_to_report`
    owners = providers.Dependency(default=None)  # `OwnerNotice`
    gate = providers.Dependency(default=None)  # a `TriggerGate`: budgets
    ids = providers.Dependency()
    users = providers.Dependency()
    channels = providers.Dependency()
    turns = providers.Dependency()
    workflows = providers.Dependency(default=None)
    storage_sync = providers.Dependency(default=None)
    clock = providers.Dependency()
    triggers_config = providers.Dependency()  # a getter: aios.yaml as it is now
    icons = providers.Dependency()  # a getter: `icons` in aios.yaml as it is now
    sources = providers.Dependency(default=[])  # `FollowUpSource`s: runs with no file

    timing = providers.Singleton(TriggerTiming)
    run_log = providers.Singleton(TriggerRunLog, runs=runs, clock=clock, ids=ids)
    quiet = providers.Singleton(
        QuietTriggerRun,
        conversations=conversations,
        places=providers.Singleton(RunPlaces, channels=channels),
        threads=providers.Singleton(ThreadOpener, channels=channels),
        resolver=resolver,
        asker=turns,
        deleter=deleter,
        delivery=delivery,
        verdicts=verdicts,
        owners=owners,
    )
    runner = providers.Singleton(
        TriggerRunner,
        users=users,
        threads=providers.Singleton(ThreadOpener, channels=channels),
        turns=turns,
        workflows=workflows,
        icons=icons,
        runs=run_log,
        quiet=quiet,
        gate=gate,
        sync=storage_sync,
    )
    loop = providers.Singleton(
        TriggerLoop,
        triggers=triggers,
        timing=timing,
        runner=runner,
        clock=clock,
        config=triggers_config,
        sources=sources,
    )
