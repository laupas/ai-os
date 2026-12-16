from pathlib import PurePosixPath

from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.ai_image_mark import AiImageMark

TEXT_KINDS = {
    ".md": ArtifactFormat.MARKDOWN,
    ".markdown": ArtifactFormat.MARKDOWN,
    ".html": ArtifactFormat.HTML,
    ".htm": ArtifactFormat.HTML,
}
PLAIN_KINDS = (".txt", ".csv", ".json", ".yaml", ".yml", ".xml", ".tsv")


class StorageWriteContent:
    """The bytes an agent's save puts in a storage, marked as AI-generated where the
    kind of file allows it (`AiContentMark` in HTML and Markdown, `AiImageMark` in a
    picture). Only text an agent writes itself, or an artifact it names."""

    def __init__(self, text_mark: AiContentMark, image_mark: AiImageMark) -> None:
        self._text_mark = text_mark
        self._image_mark = image_mark

    @staticmethod
    def kinds() -> list[str]:
        return sorted([*TEXT_KINDS, *PLAIN_KINDS])

    def text(self, path: str, content: str) -> bytes | None:
        """The text as saved under `path`; None when `path` is no kind of text file."""
        suffix = PurePosixPath(path).suffix.lower()
        if suffix in TEXT_KINDS:
            return self._text_mark.mark(TEXT_KINDS[suffix], content).encode()
        if suffix in PLAIN_KINDS:
            return content.encode()
        return None

    def artifact(self, artifact: Artifact) -> bytes:
        if artifact.from_person:
            return artifact.data
        if artifact.format.is_picture:
            return self._image_mark.mark(artifact.data)
        if artifact.format.is_text:
            return self._text_mark.mark(artifact.format, artifact.content).encode()
        return artifact.data

    @staticmethod
    def path_for(path: str, artifact: Artifact) -> str:
        """`path`, with the artifact's own ending when it gave none."""
        if PurePosixPath(path).suffix:
            return path
        return f"{path}.{artifact.format.extension}"
