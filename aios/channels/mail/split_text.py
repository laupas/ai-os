from pydantic import BaseModel


class SplitText(BaseModel):
    """A mail's text in two: what its sender wrote now, and what came with it
    (the quoted earlier mails, a forwarded one, the signature)."""

    own: str
    rest: str = ""
