import base64
import logging

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.inbound_file import InboundFile
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.message_role import MessageRole

log = logging.getLogger(__name__)

PDF_MAGIC = b"%PDF-"
MAX_BYTES = 32 * 1024 * 1024
"""Claude reads a PDF up to this size; a larger one is not kept."""


class DocumentKeeper:
    """Keeps the documents a person sent (a mail's PDFs) with the conversation, as
    artifacts marked `from_person`: the console shows them as a card (download
    only), and the agent reads them with the message.

    Only PDFs are kept, and only ones that look like one: the type a sender
    claims is not believed. They are not shown again on the channels the
    conversation lives on, since they came from one of them."""

    def __init__(
        self, store: ArtifactStore, recorder: MessageRecorder, clock: Clock, ids: IdGenerator
    ) -> None:
        self._store = store
        self._recorder = recorder
        self._clock = clock
        self._ids = ids

    async def keep(
        self, conversation_id: str, user_id: str, channel: str, files: list[InboundFile]
    ) -> tuple[list[Artifact], list[str]]:
        """The documents kept, and the names of those that were not (not a PDF, too big)."""
        kept: list[Artifact] = []
        refused: list[str] = []
        for file in files:
            if not file.data.startswith(PDF_MAGIC) or len(file.data) > MAX_BYTES:
                log.warning("document %s not kept: not a PDF or too big", file.name)
                refused.append(file.name)
                continue
            title = file.name.removesuffix(".pdf").removesuffix(".PDF") or "document"
            artifact = Artifact(
                id=self._ids.new_id(),
                conversation_id=conversation_id,
                user_id=user_id,
                title=title,
                format=ArtifactFormat.PDF,
                content=base64.b64encode(file.data).decode(),
                created_at=self._clock.now(),
                from_person=True,
            )
            await self._store.put(artifact)
            await self._recorder.record(
                conversation_id,
                MessageRole.ARTIFACT,
                title,
                channel,
                user_id,
                artifact=artifact.ref(),
            )
            kept.append(artifact)
        return kept, refused
