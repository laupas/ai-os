from dependency_injector import containers, providers

from aios.channels.channel_capability import ChannelCapability
from aios.channels.channel_catalog import ChannelCatalog
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.channel_values import ChannelValues
from aios.channels.embed.embed_channel import EmbedChannel
from aios.channels.embed.embed_channel_type import EmbedChannelType
from aios.channels.mail.held_mail_releases import HeldMailReleases
from aios.channels.mail.inbound_mail_queue import InboundMailQueue
from aios.channels.mail.mail_approval_replies import MailApprovalReplies
from aios.channels.mail.mail_hold import MailHold
from aios.channels.mail.mail_outbox import MailOutbox
from aios.channels.mail.mail_receiver_slot import MailReceiverSlot
from aios.channels.mail.mail_sender_check import MailSenderCheck
from aios.channels.mail.mail_settings_reader import MailSettingsReader
from aios.channels.mail.mail_threading import MailThreading
from aios.channels.owner_notice import OwnerNotice
from aios.channels.slack.slack_channel_type import SlackChannelType
from aios.channels.teams.teams_channel_type import TeamsChannelType
from aios.channels.telegram.telegram_channel_type import TelegramChannelType
from aios.channels.web.web_channel import WebChannel
from aios.channels.web.web_channel_type import WebChannelType
from aios.channels.web.web_event_hub import WebEventHub
from aios.config.channel_config import ChannelConfig
from aios.messaging.mail.mail_channel_type import MailChannelType
from aios.messaging.sender_directory import SenderDirectory
from aios.messaging.signal.signal_channel_type import SignalChannelType
from aios.messaging.webhook.webhook_channel_type import WebhookChannelType
from aios.messaging.webhook.webhook_poster import WebhookPoster
from aios.messaging.webhook.webhook_template import WebhookTemplate


class ChannelsContainer(containers.DeclarativeContainer):
    """Every channel ai-os can use, chatting or sending. A new channel is one
    `ChannelType` plus one entry in `types`. Channels are only created when on, so
    one that is off needs no tokens."""

    config = providers.Dependency()
    resolver = providers.Dependency()
    transcriber = providers.Dependency()
    voice_gate = providers.Dependency()
    ids = providers.Dependency()
    icons = providers.Dependency()  # a getter: `icons` in aios.yaml as it is now
    # For receiving mail (the `mail` channel's inbound half):
    users = providers.Dependency()
    authorizer = providers.Dependency()
    clock = providers.Dependency()
    mail_config = providers.Dependency()  # a getter: `mail` in aios.yaml as it is now
    mail_records = providers.Dependency()
    mail_approval_tokens = providers.Dependency()
    held_mails = providers.Dependency()
    approvals = providers.Dependency()  # the approvals collection
    data_dir = providers.Dependency()

    # All three are used by the web server: the hub observes every conversation, and the
    # server needs these very channel instances.
    web_hub = providers.Singleton(WebEventHub)
    web = providers.Singleton(WebChannel, ids=ids)
    embed = providers.Singleton(EmbedChannel, ids=ids)

    # The mail channel's parts, shared with the webhook route, the console (held
    # mail) and the `MailInbox`, which is made later and connected at start.
    mail_queue = providers.Singleton(InboundMailQueue)
    mail_releases = providers.Singleton(HeldMailReleases)
    mail_receiver = providers.Singleton(MailReceiverSlot)
    mail_threading = providers.Singleton(MailThreading, records=mail_records, clock=clock, ids=ids)
    mail_senders = providers.Singleton(
        MailSenderCheck, users=users, authorizer=authorizer, config=mail_config
    )
    mail_settings = providers.Singleton(MailSettingsReader, resolver=resolver)
    mail_hold = providers.Singleton(
        MailHold,
        held=held_mails,
        directory=providers.Callable(lambda d: d / "mail-held", data_dir),
        clock=clock,
        ids=ids,
        days=providers.Callable(lambda c: lambda: c().held_days, mail_config),
    )
    mail_outbox = providers.Singleton(
        MailOutbox, settings=mail_settings.provided.read, threading=mail_threading
    )
    mail_approvals = providers.Singleton(
        MailApprovalReplies,
        tokens=mail_approval_tokens,
        approvals=approvals,
        senders=mail_senders,
        clock=clock,
    )

    types = providers.List(
        providers.Singleton(
            SlackChannelType, transcriber=transcriber, voice_gate=voice_gate, icons=icons
        ),
        providers.Singleton(WebChannelType, channel=web),
        providers.Singleton(EmbedChannelType, channel=embed),
        providers.Singleton(SignalChannelType),
        providers.Singleton(
            MailChannelType,
            queue=mail_queue,
            releases=mail_releases,
            receiver=mail_receiver,
            hold=mail_hold,
            outbox=mail_outbox,
            approvals=mail_approvals,
        ),
        providers.Singleton(
            TeamsChannelType,
            transcriber=transcriber,
            voice_gate=voice_gate,
            icons=icons,
            emoji=providers.Callable(lambda c: c.get("teams", ChannelConfig()).emoji, config),
        ),
        providers.Singleton(WebhookChannelType),
        providers.Singleton(
            TelegramChannelType, transcriber=transcriber, voice_gate=voice_gate, icons=icons
        ),
    )
    values = providers.Singleton(ChannelValues, resolver=resolver)
    catalog = providers.Singleton(ChannelCatalog, types=types, config=config, values=values)

    directory = providers.Singleton(
        ChannelDirectory,
        factories=catalog.provided.channel_factories.call(),
        enabled=catalog.provided.enabled.call(ChannelCapability.CHAT),
    )
    # Built when a mail is held; the delegate breaks the circle through `types`.
    owner_notice = providers.Singleton(OwnerNotice, users=users, channels=directory)
    mail_hold.add_kwargs(notice=providers.Delegate(owner_notice))
    senders = providers.Singleton(
        SenderDirectory,
        factories=catalog.provided.sender_factories.call(),
        enabled=catalog.provided.enabled.call(ChannelCapability.SEND),
    )
    webhook_poster = providers.Singleton(
        WebhookPoster,
        template=providers.Singleton(WebhookTemplate, resolver=resolver),
        enabled=catalog.provided.is_on.call("webhook"),
    )
