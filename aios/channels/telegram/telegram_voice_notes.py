import logging

from aios.channels.telegram.telegram_bot_api import TelegramBotApi
from aios.channels.telegram.telegram_update_reader import FILE
from aios.channels.voice_note_download import VoiceNoteDownload
from aios.conversations.attachment import Attachment
from aios.conversations.inbound_message import InboundMessage
from aios.entities.users.language import Language
from aios.transcription.transcriber import Transcriber
from aios.users.voice_gate import VoiceGate

log = logging.getLogger(__name__)


class TelegramVoiceNotes:
    """Replaces a voice note (or audio file) in a Telegram message with its
    transcript, for senders the gate lets through, as on Slack. The file is
    fetched from Telegram only, through its file id."""

    def __init__(
        self,
        api: TelegramBotApi,
        transcriber: Transcriber,
        gate: VoiceGate,
        download: VoiceNoteDownload | None = None,
    ) -> None:
        self._api = api
        self._transcriber = transcriber
        self._gate = gate
        self._download = download or VoiceNoteDownload()

    def allowed(self, message: InboundMessage) -> bool:
        return self._gate.allows(message.sender)

    def language(self, message: InboundMessage) -> Language:
        return self._gate.language_of(message.sender)

    def may_be_told(self, message: InboundMessage) -> bool:
        return self._gate.may_be_told(message.sender)

    @staticmethod
    def audio_in(message: InboundMessage) -> Attachment | None:
        return next(
            (
                a
                for a in message.attachments
                if a.mime_type.startswith("audio/") and (a.url or "").startswith(FILE)
            ),
            None,
        )

    async def transcribe(self, message: InboundMessage) -> tuple[InboundMessage, str | None]:
        audio = self.audio_in(message)
        if audio is None or audio.url is None or not self._transcriber.is_available():
            return message, None
        url = await self._api.file_url(audio.url.removeprefix(FILE))
        data = await self._download.fetch(url)
        language = self._gate.chosen_language_of(message.sender)
        transcript = await self._transcriber.transcribe(data, audio.name, language)
        text = f"{message.text}\n{transcript}".strip()
        return message.model_copy(update={"text": text}), transcript
