import logging
from collections.abc import Awaitable, Callable

import aiohttp

from aios.conversations.attachment import Attachment
from aios.conversations.inbound_image import InboundImage
from aios.conversations.inbound_message import InboundMessage

log = logging.getLogger(__name__)

MAX_IMAGES = 10
MAX_BYTES = 20 * 1024**2

Headers = Callable[[Attachment], Awaitable[dict[str, str]]]


class ImageDownloader:
    """Downloads the images attached to a message from a chat platform, so the
    agent sees them (`InboundMessage.images`). `headers` gives what a download
    needs (a bot token); an image that fails or is too large is left out."""

    def __init__(self, headers: Headers, max_bytes: int = MAX_BYTES) -> None:
        self._headers = headers
        self._max_bytes = max_bytes

    @staticmethod
    def images_in(message: InboundMessage) -> list[Attachment]:
        return [a for a in message.attachments if a.url and a.mime_type.startswith("image/")][
            :MAX_IMAGES
        ]

    async def fetch(self, message: InboundMessage) -> InboundMessage:
        """The message with its attached images downloaded."""
        images: list[InboundImage] = []
        async with aiohttp.ClientSession() as session:
            for attachment in self.images_in(message):
                try:
                    images.append(await self._download(session, attachment))
                except Exception as exc:
                    log.warning("image %s not downloaded: %s", attachment.name, exc)
        return message.model_copy(update={"images": [*message.images, *images]})

    async def _download(
        self, session: aiohttp.ClientSession, attachment: Attachment
    ) -> InboundImage:
        assert attachment.url is not None
        headers = await self._headers(attachment)
        async with session.get(attachment.url, headers=headers) as response:
            response.raise_for_status()
            data = bytearray()
            async for chunk in response.content.iter_chunked(64 * 1024):
                data += chunk
                if len(data) > self._max_bytes:
                    raise ValueError("larger than the limit")
        return InboundImage(data=bytes(data), name=attachment.name)
