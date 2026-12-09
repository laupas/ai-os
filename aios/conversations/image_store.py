import asyncio
import base64

from aios.common.id_generator import IdGenerator
from aios.conversations.image_normalizer import ImageNormalizer
from aios.entities.conversations.stored_image import StoredImage
from aios.storage.document_store import DocumentStore

COLLECTION = "images"


class ImageStore:
    """The images sent in conversations, one document each in the data dir.

    Not a `Collection`, like `ArtifactStore`: they are read when asked for and never
    held in memory. The messages that carry them (`Message.images`) are their index;
    an image belongs to the one conversation named in it.
    """

    def __init__(self, store: DocumentStore, normalizer: ImageNormalizer, ids: IdGenerator) -> None:
        self._store = store
        self._normalizer = normalizer
        self._ids = ids

    async def add(self, conversation_id: str, data: bytes) -> StoredImage:
        """Checks and scales the image (`ImageNormalizer`) and keeps it. Raises
        `InvalidImageError` for anything that is not an image it takes."""
        normalized = await asyncio.to_thread(self._normalizer.normalize, data)
        image = StoredImage(
            id=self._ids.new_id(),
            conversation_id=conversation_id,
            mime_type=normalized.mime_type,
            width=normalized.width,
            height=normalized.height,
            data=base64.b64encode(normalized.data).decode(),
        )
        await self._store.put(COLLECTION, image.id, image.model_dump(mode="json"))
        return image

    async def get(self, image_id: str) -> StoredImage | None:
        try:
            document = await self._store.get(COLLECTION, image_id)
        except ValueError:
            return None  # not an id we could have made
        return StoredImage.model_validate(document) if document is not None else None

    async def delete(self, image_id: str) -> None:
        await self._store.delete(COLLECTION, image_id)
