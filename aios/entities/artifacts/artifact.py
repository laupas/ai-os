import base64
import re
from datetime import datetime

from pydantic import BaseModel

from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.artifacts.artifact_ref import ArtifactRef

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")
_OWN_SUFFIX = re.compile(r"\.[A-Za-z0-9_]{1,10}$")


class Artifact(BaseModel):
    """A document or picture an agent made in a conversation, such as a report of a
    run.

    It belongs to its conversation: whoever may read the conversation may open it,
    and it is deleted with it.
    """

    id: str
    conversation_id: str
    user_id: str
    title: str
    format: ArtifactFormat
    content: str
    created_at: datetime
    from_person: bool = False
    """A file a person sent (a mail's attachment), not one an agent made: it is
    not marked as AI-generated, and it is only ever handed out as a download,
    since it came from outside."""

    @property
    def file_name(self) -> str:
        stem = _UNSAFE.sub("-", self.title).strip("-.")[:80] or "artifact"
        if self.format is ArtifactFormat.TXT and _OWN_SUFFIX.search(stem):
            return stem  # a text file someone sent keeps its name: config.yaml, app.py
        return f"{stem}.{self.format.extension}"

    @property
    def data(self) -> bytes:
        """The file's bytes: the text in UTF-8, or a picture decoded."""
        if self.format.is_text:
            return self.content.encode()
        return base64.b64decode(self.content)

    def ref(self) -> ArtifactRef:
        return ArtifactRef(id=self.id, title=self.title, format=self.format)
