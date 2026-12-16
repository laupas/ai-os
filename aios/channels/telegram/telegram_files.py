import logging

from aios.channels.telegram.telegram_bot_api import TelegramBotApi
from aios.channels.telegram.telegram_update_reader import FILE
from aios.channels.voice_note_download import VoiceNoteDownload
from aios.conversations.document_types import DocumentTypes
from aios.conversations.inbound_file import InboundFile
from aios.conversations.inbound_image import InboundImage
from aios.conversations.inbound_message import InboundMessage

log = logging.getLogger(__name__)

MAX_FILES = 10
MAX_BYTES = 20 * 1024**2
"""What a bot may download from Telegram at all."""


class TelegramFiles:
    """Downloads the pictures and documents (PDFs, Office and text files) sent with
    a Telegram message, so the agent sees them as on Slack. One that fails or is
    too large is left out; the error is logged without the URL, which carries the
    token."""

    def __init__(self, api: TelegramBotApi, download: VoiceNoteDownload | None = None) -> None:
        self._api = api
        self._download = download or VoiceNoteDownload(max_bytes=MAX_BYTES)

    @staticmethod
    def wanted(message: InboundMessage) -> bool:
        return any(TelegramFiles.kind_of(a.mime_type, a.name) for a in message.attachments)

    async def fetch(self, message: InboundMessage) -> InboundMessage:
        images: list[InboundImage] = []
        files: list[InboundFile] = []
        for attachment in message.attachments[:MAX_FILES]:
            kind = self.kind_of(attachment.mime_type, attachment.name)
            if kind is None or not (attachment.url or "").startswith(FILE):
                continue
            try:
                url = await self._api.file_url((attachment.url or "").removeprefix(FILE))
                data = await self._download.fetch(url)
            except Exception as exc:
                log.warning(
                    "telegram file %s not downloaded: %s",
                    attachment.name,
                    self._api.redact(type(exc).__name__),
                )
                continue
            if kind == "image":
                images.append(InboundImage(data=data, name=attachment.name))
            else:
                files.append(
                    InboundFile(data=data, name=attachment.name, mime_type=attachment.mime_type)
                )
        return message.model_copy(
            update={"images": [*message.images, *images], "files": [*message.files, *files]}
        )

    @staticmethod
    def kind_of(mime_type: str, name: str) -> str | None:
        """`image`, `document` (a PDF, an Office or a text file), or None for what is not
        downloaded (audio is the voice notes')."""
        if mime_type.startswith("image/"):
            return "image"
        if DocumentTypes.wanted(mime_type, name):
            return "document"
        return None
