import base64
from pathlib import Path

from aios.approvals.approval_service import ApprovalService
from aios.channels.channel_directory import ChannelDirectory
from aios.channels.mail.held_mail_releases import HeldMailReleases
from aios.channels.mail.inbound_mail_queue import InboundMailQueue
from aios.channels.mail.mail_approval_replies import MailApprovalReplies
from aios.channels.mail.mail_channel import MailChannel
from aios.channels.mail.mail_hold import MailHold
from aios.channels.mail.mail_inbox import MailInbox
from aios.channels.mail.mail_outbox import MailOutbox
from aios.channels.mail.mail_parser import MailParser
from aios.channels.mail.mail_receiver_slot import MailReceiverSlot
from aios.channels.mail.mail_router import MailRouter
from aios.channels.mail.mail_sender_check import MailSenderCheck
from aios.channels.mail.mail_settings import MailSettings
from aios.channels.mail.mail_threading import MailThreading
from aios.channels.mail.mail_turn_composer import MailTurnComposer
from aios.channels.mail.mail_workflow_starter import MailWorkflowStarter
from aios.channels.mail.resend_mail_source import ResendMailSource
from aios.config.mail_config import MailConfig
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_lock_manager import ConversationLockManager
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.gateway import Gateway
from aios.conversations.turn_canceller import TurnCanceller
from aios.entities.mail.held_mail import HeldMail
from aios.entities.mail.mail_approval_token import MailApprovalToken
from aios.entities.mail.mail_record import MailRecord
from aios.entities.mail.mail_route import MailRoute
from aios.entities.users.channel_account import ChannelAccount
from aios.entities.workflows.workflow import Workflow
from aios.messaging.mail.mail_channel_type import MailChannelType
from aios.storage.collection import Collection
from aios.storage.collection_definition import CollectionDefinition
from aios.users.permission_audience import PermissionAudience
from tests.fakes.fake_resend_api import FakeResendApi
from tests.fakes.fake_workflow_starter import FakeWorkflowStarter
from tests.fakes.world import World

DOMAIN = "in.example.com"


def mail_channel_type(world: World, tmp_path: Path | None = None) -> MailChannelType:
    """A `MailChannelType` over the world, receiving nothing: for tests that only
    need the type (the console's channel list)."""
    return MailWorld(world, tmp_path or Path("/nonexistent")).channel_type()


class MailWorld:
    """The mail channel over a `World`: the real inbox, threading, hold and
    approval replies, with Resend and the workflow runner faked. Alice has the
    mail account alice@example.com; Bob (no rights) bob@example.com."""

    def __init__(self, world: World, tmp_path: Path, config: MailConfig | None = None) -> None:
        w = world
        self.world = w
        self.config = config or MailConfig()
        self.settings = MailSettings(
            api_key="re_test",
            mail_from="ai-os <ai-os@example.com>",
            webhook_secret="whsec_" + base64.b64encode(b"test-secret-for-svix").decode(),
            inbound_domain=DOMAIN,
        )
        self.api = FakeResendApi()

        def collection(name: str, entity: type) -> Collection:
            return Collection(CollectionDefinition(name=name, entity=entity), w.store)

        self.records: Collection[MailRecord] = collection("mail-records", MailRecord)
        self.tokens: Collection[MailApprovalToken] = collection(
            "mail-approval-tokens", MailApprovalToken
        )
        self.held: Collection[HeldMail] = collection("held-mails", HeldMail)
        self.routes: Collection[MailRoute] = collection("mail-routes", MailRoute)
        self.workflows: Collection[Workflow] = collection("workflows", Workflow)
        self.threading = MailThreading(self.records, w.clock, w.ids)
        self.outbox = MailOutbox(lambda: self.settings, self.threading, lambda s: self.api)
        self.senders = MailSenderCheck(w.users, w.authorizer, lambda: self.config)
        self.approval_replies = MailApprovalReplies(self.tokens, w.approvals, self.senders, w.clock)
        self.notices: list[str] = []
        self.hold = MailHold(self.held, tmp_path / "mail-held", w.clock, w.ids)
        self.queue = InboundMailQueue()
        self.releases = HeldMailReleases()
        self.receiver = MailReceiverSlot()
        self.artifacts = ArtifactStore(w.store)
        self.documents = DocumentKeeper(self.artifacts, w.recorder, w.clock, w.ids)
        self.mail_channel = MailChannel(
            ResendMailSource(self.queue, self.api),
            self.receiver,
            self.releases,
            self.hold,
            self.outbox,
            self.approval_replies,
        )
        # The world's channels plus mail, so answers and approvals reach both.
        self.channels = ChannelDirectory(
            {"fake": lambda: w.channel, "mail": lambda: self.mail_channel}, ["fake", "mail"]
        )
        self.approval_service = ApprovalService(
            w.approvals,
            w.users,
            w.authorizer,
            self.channels,
            w.clock,
            w.ids,
            lambda: 5,
            conversations=w.conversations,
        )
        self.gateway = Gateway(
            w.users,
            w.authorizer,
            w.resolver,
            w.recorder,
            ConversationLockManager(),
            TurnCanceller(),
            w.engine,
            self.channels,
            self.approval_service,
            documents=self.documents,
        )
        self.workflow_runner = FakeWorkflowStarter()
        self.router = MailRouter(
            self.routes, w.agents, self.workflows, w.users, PermissionAudience(w.authorizer)
        )
        self.inbox = MailInbox(
            MailParser(),
            self.senders,
            self.router,
            self.threading,
            MailTurnComposer(),
            self.approval_replies,
            self.hold,
            self.outbox,
            MailWorkflowStarter(
                self.workflow_runner,
                w.resolver,
                w.recorder,
                self.documents,
                ConversationDelivery(self.channels),
            ),
            self.gateway,
            self.approval_service,
            lambda: self.config,
        )
        self.receiver.connect(self.inbox)

    async def setup(self) -> "MailWorld":
        await self.world.setup()
        alice = self.world.alice.model_copy(
            update={
                "accounts": [
                    *self.world.alice.accounts,
                    ChannelAccount(channel="mail", address="Alice@Example.com"),
                ]
            }
        )
        bob = self.world.bob.model_copy(
            update={
                "accounts": [
                    *self.world.bob.accounts,
                    ChannelAccount(channel="mail", address="bob@example.com"),
                ]
            }
        )
        await self.world.users.put(alice)
        await self.world.users.put(bob)
        return self

    def channel_type(self) -> MailChannelType:
        return MailChannelType(
            queue=self.queue,
            releases=self.releases,
            receiver=self.receiver,
            hold=self.hold,
            outbox=self.outbox,
            approvals=self.approval_replies,
        )
