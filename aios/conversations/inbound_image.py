from pydantic import BaseModel


class InboundImage(BaseModel):
    """An image that came with a message, as its channel downloaded it: unchecked
    bytes of any size, until `ImageStore` keeps it."""

    data: bytes
    name: str = "image"
