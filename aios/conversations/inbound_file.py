from pydantic import BaseModel


class InboundFile(BaseModel):
    """A document that came with a message (a mail's PDF), as its channel received
    it: unchecked bytes, until `DocumentKeeper` keeps it."""

    data: bytes
    name: str
    mime_type: str
