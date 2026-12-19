from dependency_injector import containers, providers

from aios.conversations.thread_opener import ThreadOpener
from aios.goals.goal_access import GoalAccess
from aios.goals.goal_approver_check import GoalApproverCheck
from aios.goals.goal_book import GoalBook
from aios.goals.goal_check_prompt import GoalCheckPrompt
from aios.goals.goal_follow_ups import GoalFollowUps
from aios.goals.goal_links import GoalLinks
from aios.goals.goal_overdue_notice import GoalOverdueNotice
from aios.goals.goal_owner_check import GoalOwnerCheck
from aios.goals.goal_text import GoalText
from aios.tools.message_recipients import MessageRecipients
from aios.triggers.trigger_run_log import TriggerRunLog


class GoalsContainer(containers.DeclarativeContainer):
    """Goals: who may see and change them, the one writer, and their follow-ups,
    which the trigger loop runs (`GoalFollowUps` is one of its sources)."""

    goals = providers.Dependency()
    conversations = providers.Dependency()
    workflow_runs = providers.Dependency(default=None)
    resolver = providers.Dependency()
    users = providers.Dependency()
    teams = providers.Dependency(default=None)
    authorizer = providers.Dependency()
    trigger_runs = providers.Dependency()  # the collection: the follow-ups' records
    channels = providers.Dependency()
    clock = providers.Dependency()
    ids = providers.Dependency()
    config = providers.Dependency()  # a getter: `goals` in aios.yaml now
    timezone = providers.Dependency()  # a getter: `timezone` in aios.yaml now
    public_url = providers.Dependency(default=None)

    run_log = providers.Singleton(TriggerRunLog, runs=trigger_runs, clock=clock, ids=ids)
    access = providers.Singleton(GoalAccess, authorizer=authorizer)
    owners = providers.Singleton(
        GoalOwnerCheck,
        recipients=providers.Singleton(MessageRecipients, users=users, teams=teams),
        authorizer=authorizer,
        users=users,
    )
    links = providers.Singleton(GoalLinks, conversations=conversations, workflow_runs=workflow_runs)
    book = providers.Singleton(
        GoalBook, goals=goals, clock=clock, ids=ids, links=links, resolver=resolver
    )
    text = providers.Singleton(GoalText, users=users, teams=teams)
    approver_check = providers.Singleton(GoalApproverCheck)
    overdue = providers.Singleton(
        GoalOverdueNotice,
        goals=goals,
        book=book,
        users=users,
        threads=providers.Singleton(ThreadOpener, channels=channels),
        timezone=timezone,
        public_url=public_url,
    )
    follow_ups = providers.Singleton(
        GoalFollowUps,
        goals=goals,
        book=book,
        users=users,
        teams=teams,
        prompt=providers.Singleton(GoalCheckPrompt),
        runs=run_log,
        resolver=resolver,
        config=config,
        overdue=overdue,
        timezone=timezone,
    )
