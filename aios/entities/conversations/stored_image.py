from pydantic import BaseModel

from aios.entities.conversations.image_ref import ImageRef


class StoredImage(BaseModel):
    """An image someone sent in a conversation, as ai-os keeps it: already checked
    and scaled down (`ImageNormalizer`), so it is what the agent saw."""

    id: str
    conversation_id: str
    mime_type: str
    width: int
    height: int
    data: str
    """Base64, as the Claude API takes it."""

    def ref(self) -> ImageRef:
        return ImageRef(id=self.id, mime_type=self.mime_type, width=self.width, height=self.height)
