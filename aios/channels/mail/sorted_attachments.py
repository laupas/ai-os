from pydantic import BaseModel

from aios.conversations.inbound_file import InboundFile
from aios.conversations.inbound_image import InboundImage


class SortedAttachments(BaseModel):
    images: list[InboundImage] = []
    files: list[InboundFile] = []
    unopened: list[str] = []
    """Names of the attachments the agent does not get (other types, past the limit)."""
