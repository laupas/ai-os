from collections.abc import Callable

from aios.channels.channel_capability import ChannelCapability
from aios.channels.channel_check_result import ChannelCheckResult
from aios.channels.channel_type import ChannelType
from aios.channels.message_channel import MessageChannel
from aios.channels.message_chunker import MessageChunker
from aios.channels.setup_problem import SetupProblem
from aios.channels.setup_step import SetupStep
from aios.channels.telegram.markdown_to_telegram_html import MarkdownToTelegramHtml
from aios.channels.telegram.telegram_api_error import TelegramApiError
from aios.channels.telegram.telegram_bot_api import TELEGRAM_API, TelegramBotApi
from aios.channels.telegram.telegram_channel import TelegramChannel
from aios.channels.telegram.telegram_files import TelegramFiles
from aios.channels.telegram.telegram_voice_notes import TelegramVoiceNotes
from aios.config.icons_config import IconsConfig
from aios.transcription.transcriber import Transcriber
from aios.users.voice_gate import VoiceGate
from aios.variables.variable_field import VariableField

TOKEN = "TELEGRAM_BOT_TOKEN"


class TelegramChannelType(ChannelType):
    """Telegram through a bot of its own, by long polling: no public address."""

    def __init__(
        self,
        transcriber: Transcriber,
        voice_gate: VoiceGate,
        chunk_size: int = 3500,
        icons: Callable[[], IconsConfig] = IconsConfig,
        base_url: str = TELEGRAM_API,
    ) -> None:
        self._transcriber = transcriber
        self._voice_gate = voice_gate
        self._chunk_size = chunk_size
        self._icons = icons
        self._base_url = base_url

    @property
    def name(self) -> str:
        return "telegram"

    @property
    def title(self) -> str:
        return "Telegram"

    @property
    def description(self) -> str:
        return (
            "Chat with a Telegram bot, with progress, a stop button and approval buttons, "
            "voice notes and pictures. ai-os asks Telegram for messages, so no public "
            "address is needed."
        )

    @property
    def capabilities(self) -> set[ChannelCapability]:
        return {ChannelCapability.CHAT}

    @property
    def fields(self) -> list[VariableField]:
        return [
            VariableField(
                variable=TOKEN,
                label="Bot token",
                hint="From @BotFather, after /newbot.",
                placeholder="123456789:AA…",
            )
        ]

    @property
    def setup(self) -> list[SetupStep]:
        return [
            SetupStep(
                text="In Telegram, write to @BotFather: /newbot, then a name and a username "
                "ending in bot.",
                link="https://t.me/BotFather",
                details=[
                    "BotFather answers with the token: paste it into Bot token below.",
                    "Use one bot per ai-os installation: two programs asking for the same "
                    "bot's messages take them from each other.",
                ],
            ),
            SetupStep(
                text="For groups: /setprivacy in BotFather, pick the bot, Disable; or keep it "
                "on and mention the bot in each message that starts a conversation.",
                details=[
                    "With privacy on, the bot sees only messages that mention it, replies "
                    "to it and commands. That is enough: a reply continues a conversation.",
                ],
            ),
            SetupStep(
                text="Enter the token below and Test, then switch the channel on, save, and "
                "restart ai-os.",
                details=["Green means Telegram accepts the token and names the bot."],
            ),
            SetupStep(
                text="For each person: they write /start to the bot, which tells them their "
                "Telegram id; add it as a telegram account under Settings → Users.",
                details=[
                    "The id is a number such as 123456789; a @username is not used, since "
                    "its owner can change it.",
                    "They need the chat permission, and voice for voice notes.",
                ],
            ),
            SetupStep(
                text="Using it: a private chat with the bot is one conversation until /new. "
                "In a group, mention the bot to start a conversation; replies continue it.",
                details=["Telegram conversations also show in this console."],
            ),
        ]

    @property
    def problems(self) -> list[SetupProblem]:
        return [
            SetupProblem(
                symptom='Test: "401: Unauthorized".',
                fix="The token is wrong or was revoked: /token in BotFather gives the current one.",
            ),
            SetupProblem(
                symptom='The log says "409: Conflict".',
                fix=(
                    "Another program polls this bot, or a webhook is set for it. Stop the "
                    "other program, or remove the webhook (open "
                    "https://api.telegram.org/bot<token>/deleteWebhook once)."
                ),
            ),
            SetupProblem(
                symptom="The bot stays silent in a group.",
                fix="Mention it (@yourbot) or reply to one of its messages, or turn its "
                "privacy off in BotFather and add it to the group again.",
            ),
            SetupProblem(
                symptom='The bot answers "Sorry, you are not allowed to use ai-os".',
                fix="Add the person's Telegram id (/start tells it) as a telegram account "
                "under Settings → Users; they need the chat permission.",
            ),
        ]

    def create_channel(self, values: dict[str, str | None]) -> MessageChannel:
        api = TelegramBotApi(values[TOKEN] or "", self._base_url)
        return TelegramChannel(
            api=api,
            converter=MarkdownToTelegramHtml(),
            chunker=MessageChunker(size=self._chunk_size),
            voice_notes=TelegramVoiceNotes(api, self._transcriber, self._voice_gate),
            files=TelegramFiles(api),
            icons=self._icons,
        )

    async def check(self, values: dict[str, str | None]) -> ChannelCheckResult:
        if not values[TOKEN]:
            return ChannelCheckResult(ok=False, detail="the bot token is needed")
        try:
            me = await TelegramBotApi(values[TOKEN] or "", self._base_url).get_me()
        except TelegramApiError as exc:
            return ChannelCheckResult(ok=False, detail=str(exc))
        return ChannelCheckResult(ok=True, detail=f"signed in as @{me.get('username')}")
