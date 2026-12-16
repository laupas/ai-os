from aios.conversations.document_error import DocumentError
from aios.conversations.document_reader import MAX_CHARS
from aios.entities.artifacts.artifact_format import ArtifactFormat

BOMS = {b"\xff\xfe": "utf-16", b"\xfe\xff": "utf-16"}
CONTROL_SHARE = 0.01
"""Text holds next to no control characters but tab, newline, carriage return,
form feed and escape; a file with more than this share of them is binary."""
ALLOWED_CONTROLS = frozenset("\t\n\r\f\v\x1b")


class PlainTextReader:
    """Reads a text file a person sent: a CSV, a .txt, code, YAML, JSON, a config
    file. Text has no signature, so it is told by what it holds: no NUL bytes,
    next to no control characters, and UTF-8 (or UTF-16 with its byte order mark).
    Windows-1252, which is what Excel writes a CSV in here, is believed only for
    the names in `legacy` (`.csv`, `.txt`), since any binary file decodes as it.

    `suffixes` limits the reader to those names (the CSV one); None takes any name.
    Cut at `MAX_CHARS`, saying so."""

    def __init__(
        self,
        format: ArtifactFormat,
        label: str,
        suffixes: tuple[str, ...] | None = None,
        legacy: tuple[str, ...] = (".csv", ".txt"),
    ) -> None:
        self.format = format
        self._label = label
        self._suffixes = suffixes
        self._legacy = legacy

    def readable(self, data: bytes, name: str) -> bool:
        if self._suffixes is not None and not name.lower().endswith(self._suffixes):
            return False
        try:
            self._decode(data, name)
        except DocumentError:
            return False
        return True

    def text(self, data: bytes, title: str = "file") -> str:
        text = self._decode(data, title, strict=False)
        if len(text) > MAX_CHARS:
            text = text[:MAX_CHARS] + "\n[The rest of the file is left out: it is too long.]"
        return f'{self._label} "{title}":\n\n{text}'

    @staticmethod
    def decoded(data: bytes) -> str:
        """A file already kept as text, decoded the way `text` reads it."""
        return PlainTextReader(ArtifactFormat.TXT, "")._decode(data, "", strict=False)

    def _decode(self, data: bytes, name: str, strict: bool = True) -> str:
        """`strict` is for telling text from binary; reading a file already kept as
        text (by its title, which may have lost its suffix) never refuses it."""
        text = self._decoded(data, name, strict)
        if strict and text:
            controls = sum(1 for c in text if c < " " and c not in ALLOWED_CONTROLS)
            if controls > len(text) * CONTROL_SHARE:
                raise DocumentError("not a text file")
        return text

    def _decoded(self, data: bytes, name: str, strict: bool) -> str:
        for bom, encoding in BOMS.items():
            if data.startswith(bom):
                try:
                    return data.decode(encoding)
                except UnicodeDecodeError as exc:
                    raise DocumentError("not a text file") from exc
        if strict and b"\0" in data:
            raise DocumentError("not a text file")
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            if strict and not name.lower().endswith(self._legacy):
                raise DocumentError("not a text file (nor UTF-8)") from None
            return data.decode("cp1252", errors="replace")
