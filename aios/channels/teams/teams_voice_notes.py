import logging

from aios.channels.voice_note_download import VoiceNoteDownload
from aios.conversations.attachment import Attachment
from aios.conversations.inbound_message import InboundMessage
from aios.entities.users.language import Language
from aios.transcription.transcriber import Transcriber
from aios.users.voice_gate import VoiceGate

log = logging.getLogger(__name__)

AUDIO_EXTENSIONS = (".m4a", ".mp3", ".mp4", ".ogg", ".oga", ".wav", ".webm", ".aac", ".flac")


class TeamsVoiceNotes:
    """Replaces an audio file sent in a Teams chat with its transcript. Teams hands
    the bot a download link that is already signed, so no token goes with it. Only
    for senders the gate lets through."""

    def __init__(
        self,
        transcriber: Transcriber,
        gate: VoiceGate,
        download: VoiceNoteDownload | None = None,
    ) -> None:
        self._transcriber = transcriber
        self._gate = gate
        self._download = download or VoiceNoteDownload()

    def allowed(self, message: InboundMessage) -> bool:
        """Whether its sender may have a voice note transcribed (`VoiceGate`)."""
        return self._gate.allows(message.sender)

    def language(self, message: InboundMessage) -> Language:
        """The sender's language, for what is said back about their voice note."""
        return self._gate.language_of(message.sender)

    def may_be_told(self, message: InboundMessage) -> bool:
        """Whether to tell the sender why their voice note was not listened to."""
        return self._gate.may_be_told(message.sender)

    def audio_in(self, message: InboundMessage) -> Attachment | None:
        return next(
            (a for a in message.attachments if a.name.lower().endswith(AUDIO_EXTENSIONS)), None
        )

    async def transcribe(self, message: InboundMessage) -> tuple[InboundMessage, str | None]:
        """Returns the message with the transcript as text, and the transcript."""
        audio = self.audio_in(message)
        if audio is None or audio.url is None or not self._transcriber.is_available():
            return message, None
        data = await self._download.fetch(audio.url)
        language = self._gate.chosen_language_of(message.sender)
        transcript = await self._transcriber.transcribe(data, audio.name, language)
        text = f"{message.text}\n{transcript}".strip()
        return message.model_copy(update={"text": text}), transcript
