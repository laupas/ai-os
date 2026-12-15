import base64
import re
from typing import Any

from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_file_error import ConversationFileError
from aios.conversations.image_store import ImageStore

REFERENCE = re.compile(r"aios:(image|artifact)/([0-9a-f]{16})")


class ConversationFiles:
    """The files of a conversation (the images sent in it, the artifacts made in it)
    as references an agent can name, and put into a connector tool call for it.

    The model sees a picture but cannot write its bytes back out, so a tool call
    names `aios:image/<id>` or `aios:artifact/<id>` and ai-os replaces it with the
    file as a `data:` URL before the connector gets the call. Only a whole argument
    value is replaced, in lists and objects too, and only by a file of the turn's
    own conversation: another one's, or none, refuses the call.
    """

    @staticmethod
    def image_ref(image_id: str) -> str:
        return f"aios:image/{image_id}"

    @staticmethod
    def artifact_ref(artifact_id: str) -> str:
        return f"aios:artifact/{artifact_id}"

    def __init__(self, artifacts: ArtifactStore, images: ImageStore) -> None:
        self._artifacts = artifacts
        self._images = images

    async def fill(self, conversation_id: str, tool_input: dict[str, Any]) -> dict[str, Any]:
        """`tool_input` with each reference replaced by its file; unchanged, the
        same object, when it names none. Raises `ConversationFileError`."""
        if not self._names_one(tool_input):
            return tool_input
        return await self._filled(conversation_id, tool_input)

    def _names_one(self, value: Any) -> bool:
        if isinstance(value, str):
            return REFERENCE.fullmatch(value.strip()) is not None
        if isinstance(value, dict):
            return any(self._names_one(v) for v in value.values())
        if isinstance(value, list):
            return any(self._names_one(v) for v in value)
        return False

    async def _filled(self, conversation_id: str, value: Any) -> Any:
        if isinstance(value, str):
            match = REFERENCE.fullmatch(value.strip())
            return await self._data_url(conversation_id, *match.groups()) if match else value
        if isinstance(value, dict):
            return {k: await self._filled(conversation_id, v) for k, v in value.items()}
        if isinstance(value, list):
            return [await self._filled(conversation_id, v) for v in value]
        return value

    async def _data_url(self, conversation_id: str, kind: str, file_id: str) -> str:
        if kind == "image":
            image = await self._images.get(file_id)
            if image is not None and image.conversation_id == conversation_id:
                return f"data:{image.mime_type};base64,{image.data}"
        else:
            artifact = await self._artifacts.get(file_id)
            if artifact is not None and artifact.conversation_id == conversation_id:
                if not artifact.format.is_text:
                    return f"data:{artifact.format.mime_type};base64,{artifact.content}"
                data = base64.b64encode(artifact.content.encode()).decode()
                return f"data:{artifact.format.mime_type};charset=utf-8;base64,{data}"
        raise self._not_here(kind, file_id)

    async def picture(self, conversation_id: str, reference: str) -> tuple[str, bytes]:
        """The picture `reference` names (an image sent here, or a picture an agent
        made here) as its type and bytes. Raises `ConversationFileError` for anything
        else: a document, another conversation's file, no reference at all."""
        match = REFERENCE.fullmatch(reference.strip())
        if match is None:
            raise ConversationFileError(
                f"{reference!r} is no reference; name an aios:image/<id> or "
                "aios:artifact/<id> of this conversation."
            )
        kind, file_id = match.groups()
        if kind == "image":
            image = await self._images.get(file_id)
            if image is not None and image.conversation_id == conversation_id:
                return image.mime_type, base64.b64decode(image.data)
        else:
            artifact = await self._artifacts.get(file_id)
            if artifact is not None and artifact.conversation_id == conversation_id:
                if not artifact.format.is_picture:
                    raise ConversationFileError(f"aios:artifact/{file_id} is no picture.")
                return artifact.format.mime_type, artifact.data
        raise self._not_here(kind, file_id)

    async def file(self, conversation_id: str, reference: str) -> tuple[str, bytes]:
        """Any file `reference` names in this conversation, a document too, as its
        type and bytes, for a human to look at. Raises `ConversationFileError`."""
        match = REFERENCE.fullmatch(reference.strip())
        if match is not None and match.group(1) == "artifact":
            artifact = await self._artifacts.get(match.group(2))
            if artifact is not None and artifact.conversation_id == conversation_id:
                return artifact.format.mime_type, artifact.data
        return await self.picture(conversation_id, reference)

    @staticmethod
    def _not_here(kind: str, file_id: str) -> ConversationFileError:
        return ConversationFileError(
            f"aios:{kind}/{file_id} is not a file of this conversation; name only the "
            "references given in it."
        )
