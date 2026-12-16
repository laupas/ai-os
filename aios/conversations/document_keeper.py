import base64
import logging

from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.document_readers import DocumentReaders
from aios.conversations.inbound_file import InboundFile
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.message_role import MessageRole

log = logging.getLogger(__name__)


class DocumentKeeper:
    """Keeps the documents a person sent (a mail's PDFs, a Word file from the
    console) with the conversation, as artifacts marked `from_person`: the console
    shows them as a card (download only), and the agent reads them with the message
    (all but a PDF as text, `DocumentReaders`).

    Only PDFs, xlsx, docx and pptx files, CSV and text files are kept, and only ones
    that are one: the type a sender claims is not believed. They are not shown
    again on the channels the conversation lives on, since they came from one of
    them."""

    def __init__(
        self,
        store: ArtifactStore,
        recorder: MessageRecorder,
        clock: Clock,
        ids: IdGenerator,
        readers: DocumentReaders | None = None,
    ) -> None:
        self._store = store
        self._recorder = recorder
        self._clock = clock
        self._ids = ids
        self._readers = readers or DocumentReaders.standard()

    async def keep(
        self, conversation_id: str, user_id: str, channel: str, files: list[InboundFile]
    ) -> tuple[list[Artifact], list[str]]:
        """The documents kept, and the names of those that were not (no document
        read here, too big)."""
        kept: list[Artifact] = []
        refused: list[str] = []
        for file in files:
            format = self._readers.format_of(file.data, file.name)
            if format is None:
                log.warning("document %s not kept: no document read here, or too big", file.name)
                refused.append(file.name)
                continue
            artifact = Artifact(
                id=self._ids.new_id(),
                conversation_id=conversation_id,
                user_id=user_id,
                title=self._title(file.name, format),
                format=format,
                content=base64.b64encode(file.data).decode(),
                created_at=self._clock.now(),
                from_person=True,
            )
            await self._store.put(artifact)
            await self._recorder.record(
                conversation_id,
                MessageRole.ARTIFACT,
                artifact.title,
                channel,
                user_id,
                artifact=artifact.ref(),
            )
            kept.append(artifact)
        return kept, refused

    @staticmethod
    def _title(name: str, format: ArtifactFormat) -> str:
        """The name without the extension the download puts back."""
        suffix = f".{format.extension}"
        if name.lower().endswith(suffix):
            return name[: -len(suffix)] or "document"
        return name or "document"
