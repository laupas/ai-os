import io
import zipfile
from typing import Any

from defusedxml import ElementTree

from aios.conversations.document_error import DocumentError

ZIP_MAGIC = b"PK\x03\x04"
MAX_UNPACKED = 256 * 1024**2
"""An Office file is a zip: one that unpacks to more than this is refused unopened."""


class OfficeArchive:
    """Opens an Office file (xlsx, docx, pptx: a zip of XML parts) safely: a zip
    bomb is refused before anything is unpacked, and the XML is parsed without DTDs
    or entities (`defusedxml`)."""

    @staticmethod
    def open(data: bytes, required: str) -> zipfile.ZipFile:
        """The archive, which the caller closes. Raises `DocumentError` unless it is
        a zip holding the part `required` (`word/document.xml`)."""
        if not data.startswith(ZIP_MAGIC):
            raise DocumentError("not an Office file")
        try:
            archive = zipfile.ZipFile(io.BytesIO(data))
        except zipfile.BadZipFile as exc:
            raise DocumentError("a damaged Office file") from exc
        if sum(i.file_size for i in archive.infolist()) > MAX_UNPACKED:
            archive.close()
            raise DocumentError("the file unpacks too large")
        if required not in archive.namelist():
            archive.close()
            raise DocumentError("not this kind of Office file")
        return archive

    @staticmethod
    def xml(archive: zipfile.ZipFile, part: str) -> Any | None:
        """The part's parsed XML root, or None when there is no such part."""
        if part not in archive.namelist():
            return None
        try:
            return ElementTree.fromstring(archive.read(part))
        except Exception as exc:
            raise DocumentError(f"{part} cannot be read: {type(exc).__name__}") from exc
