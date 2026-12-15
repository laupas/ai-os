from dependency_injector import containers, providers

from aios.channels.mail.mail_inbox import MailInbox
from aios.channels.mail.mail_inbox_binding import MailInboxBinding
from aios.channels.mail.mail_parser import MailParser
from aios.channels.mail.mail_router import MailRouter
from aios.channels.mail.mail_turn_composer import MailTurnComposer
from aios.channels.mail.mail_workflow_starter import MailWorkflowStarter


class MailContainer(containers.DeclarativeContainer):
    """What happens to received mail (`MailInbox`). Made after the gateway and the
    workflows, which it hands mail to, and connected to the mail channel's
    stand-in at start (`binding`, a startup step)."""

    channels = providers.DependenciesContainer()  # ChannelsContainer
    routes = providers.Dependency()
    agents = providers.Dependency()  # the agents collection
    workflows = providers.Dependency()  # the workflows collection
    users = providers.Dependency()
    audience = providers.Dependency()
    workflow_starter = providers.Dependency()
    resolver = providers.Dependency()
    recorder = providers.Dependency()
    documents = providers.Dependency()
    delivery = providers.Dependency()
    inbound = providers.Dependency()  # the gateway
    answers = providers.Dependency()  # the approval service
    config = providers.Dependency()  # a getter: `mail` in aios.yaml as it is now

    router = providers.Singleton(
        MailRouter,
        routes=routes,
        agents=agents,
        workflows=workflows,
        users=users,
        audience=audience,
    )
    inbox = providers.Singleton(
        MailInbox,
        parser=providers.Singleton(MailParser),
        senders=channels.mail_senders,
        router=router,
        threading=channels.mail_threading,
        composer=providers.Singleton(MailTurnComposer),
        approvals=channels.mail_approvals,
        hold=channels.mail_hold,
        outbox=channels.mail_outbox,
        workflows=providers.Singleton(
            MailWorkflowStarter,
            workflows=workflow_starter,
            resolver=resolver,
            recorder=recorder,
            documents=documents,
            delivery=delivery,
        ),
        inbound=inbound,
        answers=answers,
        config=config,
    )
    binding = providers.Singleton(MailInboxBinding, slot=channels.mail_receiver, inbox=inbox)
