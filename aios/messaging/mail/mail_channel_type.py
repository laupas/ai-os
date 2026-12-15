import aiohttp

from aios.channels.channel_capability import ChannelCapability
from aios.channels.channel_check_result import ChannelCheckResult
from aios.channels.channel_type import ChannelType
from aios.channels.mail.held_mail_releases import HeldMailReleases
from aios.channels.mail.inbound_mail_queue import InboundMailQueue
from aios.channels.mail.mail_approval_replies import MailApprovalReplies
from aios.channels.mail.mail_channel import MailChannel
from aios.channels.mail.mail_hold import MailHold
from aios.channels.mail.mail_outbox import MailOutbox
from aios.channels.mail.mail_receiver import MailReceiver
from aios.channels.mail.mail_settings import INBOUND_DOMAIN, WEBHOOK_SECRET
from aios.channels.mail.resend_mail_api import ResendMailApi
from aios.channels.mail.resend_mail_source import ResendMailSource
from aios.channels.message_channel import MessageChannel
from aios.channels.setup_problem import SetupProblem
from aios.channels.setup_step import SetupStep
from aios.messaging.mail.mail_over_resend_sender import MailOverResendSender
from aios.messaging.message_sender import MessageSender
from aios.variables.variable_field import VariableField

KEY = "RESEND_API_KEY"
FROM = "AIOS_MAIL_FROM"
DOMAINS_URL = "https://api.resend.com/domains"


class MailChannelType(ChannelType):
    """Mail through the Resend API: sent by agents (`send_message`), and with an
    inbound domain at Resend and its webhook, received as a chat (`MailChannel`).

    Its parts are made once in `ChannelsContainer` and shared with the console
    (held mail) and the webhook route, so they are handed in here."""

    def __init__(
        self,
        queue: InboundMailQueue,
        releases: HeldMailReleases,
        receiver: MailReceiver,
        hold: MailHold,
        outbox: MailOutbox,
        approvals: MailApprovalReplies,
    ) -> None:
        self._queue = queue
        self._releases = releases
        self._receiver = receiver
        self._hold = hold
        self._outbox = outbox
        self._approvals = approvals

    @property
    def name(self) -> str:
        return "mail"

    @property
    def title(self) -> str:
        return "Mail"

    @property
    def description(self) -> str:
        return (
            "Agents send mail to users' addresses through Resend. With an inbound domain, "
            "people also write to ai-os by mail and get the answer by mail."
        )

    @property
    def capabilities(self) -> set[ChannelCapability]:
        return {ChannelCapability.CHAT, ChannelCapability.SEND}

    @property
    def starts_without_values(self) -> bool:
        return True  # receiving is optional; without its values the channel only sends

    @property
    def fields(self) -> list[VariableField]:
        return [
            VariableField(
                variable=KEY,
                label="Resend API key",
                hint="resend.com → API Keys.",
                placeholder="re_…",
            ),
            VariableField(
                variable=FROM,
                label="From",
                hint="An address at a domain verified in Resend.",
                secret=False,
                placeholder="ai-os <ai-os@example.com>",
            ),
            VariableField(
                variable=INBOUND_DOMAIN,
                label="Inbound domain",
                hint=(
                    "To receive mail: the domain whose MX points at Resend, e.g. "
                    "in.example.com. Any address there reaches ai-os."
                ),
                secret=False,
                required=False,
                placeholder="in.example.com",
            ),
            VariableField(
                variable=WEBHOOK_SECRET,
                label="Webhook signing secret",
                hint=(
                    "To receive mail: Resend → Webhooks → the email.received webhook → "
                    "Signing secret."
                ),
                required=False,
                placeholder="whsec_…",
            ),
        ]

    @property
    def setup(self) -> list[SetupStep]:
        return [
            SetupStep(
                text=(
                    "Create a Resend account and add the domain to send from; add the DNS "
                    "records Resend shows at your DNS provider, and wait until the domain is "
                    "Verified."
                ),
                link="https://resend.com/domains",
                details=[
                    "Sending is enough for agents to mail people; the steps marked "
                    "Receiving are only for people writing to ai-os by mail.",
                ],
            ),
            SetupStep(
                text="Create an API key; sending access is enough.",
                link="https://resend.com/api-keys",
                details=[
                    "It is shown once: paste it into the key below.",
                ],
            ),
            SetupStep(
                text=(
                    "Enter the key and a From address at the verified domain, and Test. Then "
                    "switch the channel on, save, and restart ai-os."
                ),
                details=[
                    "The From address may carry a name: ai-os <ai-os@example.com>.",
                ],
            ),
            SetupStep(
                text=(
                    "For each person: their mail address as a mail account under Settings → Users."
                ),
                details=[
                    "Agents can then mail them, subject to approvals.",
                    "Only mail from such an address reaches an agent; with the chat right.",
                ],
            ),
            SetupStep(
                text=(
                    "Receiving: in Resend, add a receiving domain (Domains → Receiving, e.g. "
                    "in.example.com) and the MX record it shows. Enter it as Inbound domain."
                ),
                link="https://resend.com/domains",
                details=[
                    "Every address at that domain reaches ai-os: invoices@… can go to a "
                    "workflow, anything else to the orchestrator (mail routes, see README).",
                    "Use a domain of its own, not the one your people's mailboxes are at.",
                ],
            ),
            SetupStep(
                text=(
                    "Receiving: Resend → Webhooks → Add webhook, event email.received, URL "
                    "https://<your ai-os>/hooks/mail/resend. Copy its signing secret into "
                    "Webhook signing secret, save, and restart ai-os."
                ),
                details=[
                    "ai-os must be reachable from the internet at that address.",
                    "A mail from an address no user has, or that fails DMARC, is held for "
                    "an administrator below and never answered (mail.unknown_senders).",
                ],
            ),
        ]

    @property
    def problems(self) -> list[SetupProblem]:
        return [
            SetupProblem(
                symptom='Test: "key accepted, but … is not a verified domain".',
                fix=(
                    "Verify the From address's domain in Resend (the DNS records), or use an "
                    "address at a domain that is verified."
                ),
            ),
            SetupProblem(
                symptom='Test: "Resend refused the key".',
                fix="Create a new API key in Resend and enter it again.",
            ),
            SetupProblem(
                symptom="Mail sent to ai-os never shows up, not even as held.",
                fix=(
                    "Check the webhook's deliveries in Resend: a 404 means the signing secret "
                    "or the inbound domain is not set (restart after setting them), or the "
                    "signature does not match the secret."
                ),
            ),
            SetupProblem(
                symptom="Mail from a known person is held as not_authenticated.",
                fix=(
                    "Their domain does not pass DMARC (see the detail). Fix their domain's "
                    "SPF/DKIM, or lower mail.require in aios.yaml (dkim, spf or none)."
                ),
            ),
        ]

    def create_channel(self, values: dict[str, str | None]) -> MessageChannel:
        return MailChannel(
            source=ResendMailSource(self._queue, ResendMailApi(values[KEY])),
            receiver=self._receiver,
            releases=self._releases,
            hold=self._hold,
            outbox=self._outbox,
            approvals=self._approvals,
        )

    def create_sender(self, values: dict[str, str | None]) -> MessageSender:
        return MailOverResendSender(api_key=values[KEY], mail_from=values[FROM])

    async def check(self, values: dict[str, str | None]) -> ChannelCheckResult:
        if not values[KEY] or not values[FROM]:
            return ChannelCheckResult(ok=False, detail="the key and the from address are needed")
        headers = {"Authorization": f"Bearer {values[KEY]}"}
        try:
            async with aiohttp.ClientSession(headers=headers) as session:
                async with session.get(DOMAINS_URL) as response:
                    body = await response.json(content_type=None)
                    status = response.status
        except (aiohttp.ClientError, ValueError) as exc:
            return ChannelCheckResult(ok=False, detail=f"Resend unreachable: {exc}")
        # A key for sending only may not list domains, which still proves it valid.
        if status == 401 and isinstance(body, dict) and body.get("name") == "restricted_api_key":
            return ChannelCheckResult(ok=True, detail="key accepted (sending only)")
        if status >= 300:
            message = body.get("message") if isinstance(body, dict) else None
            return ChannelCheckResult(
                ok=False, detail=f"Resend refused the key: {message or status}"
            )
        sender_domain = (values[FROM] or "").rsplit("@", 1)[-1].strip("> ").lower()
        verified = {
            d.get("name", "").lower()
            for d in (body.get("data") or [])
            if d.get("status") == "verified"
        }
        if sender_domain not in verified:
            return ChannelCheckResult(
                ok=False, detail=f"key accepted, but {sender_domain} is not a verified domain"
            )
        return ChannelCheckResult(ok=True, detail=f"key accepted, {sender_domain} verified")
