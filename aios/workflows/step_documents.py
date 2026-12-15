import logging

from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_files import REFERENCE
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storage.collection import Collection

log = logging.getLogger(__name__)

MAX_DOCUMENTS = 10


class StepDocuments:
    """The PDFs a workflow's agent step names (`documents`): each
    `aios:artifact/<id>` in the rendered text that is a PDF in a conversation the
    run's user may read. Anything else named there is left out, so a step cannot
    hand an agent a file its user could not open themselves."""

    def __init__(self, artifacts: ArtifactStore, conversations: Collection[Conversation]) -> None:
        self._artifacts = artifacts
        self._conversations = conversations

    async def resolve(self, text: str, user: User) -> list[Artifact]:
        found: list[Artifact] = []
        for kind, artifact_id in REFERENCE.findall(text):
            if kind != "artifact" or any(a.id == artifact_id for a in found):
                continue
            artifact = await self._artifacts.get(artifact_id)
            conversation = self._conversations.get(artifact.conversation_id) if artifact else None
            if (
                artifact is None
                or artifact.format is not ArtifactFormat.PDF
                or conversation is None
                or not conversation.readable_by(user)
            ):
                log.warning("workflow step: document %s left out", artifact_id)
                continue
            found.append(artifact)
            if len(found) == MAX_DOCUMENTS:
                break
        return found
