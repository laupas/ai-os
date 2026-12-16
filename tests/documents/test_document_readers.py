import base64
import io
import zipfile
from datetime import UTC, datetime

import pytest

from aios.conversations.document_error import DocumentError
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.document_preview import DocumentPreview
from aios.conversations.document_readers import DocumentReaders
from aios.conversations.document_types import DocumentTypes
from aios.conversations.inbound_file import InboundFile
from aios.conversations.slides_reader import SlidesReader
from aios.conversations.word_reader import WordReader
from aios.engine.document_block import DocumentBlock
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from tests.conversations.test_artifacts import _conversation_id, _setup

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
PNS = (
    'xmlns:p="http://schemas.openxmlformats.org/presentationml/2006/main" '
    'xmlns:a="http://schemas.openxmlformats.org/drawingml/2006/main" '
    'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
)
RELS = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
NOTES = "http://schemas.openxmlformats.org/officeDocument/2006/relationships/notesSlide"


def _zip(parts: dict[str, str]) -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for name, body in parts.items():
            z.writestr(name, body)
    return out.getvalue()


def _p(text: str, props: str = "") -> str:
    return f"<w:p><w:pPr>{props}</w:pPr><w:r><w:t>{text}</w:t></w:r></w:p>"


def _docx() -> bytes:
    body = (
        _p("Mietvertrag", '<w:pStyle w:val="berschrift1"/>')
        + _p("Die Parteien vereinbaren:")
        + _p("Miete monatlich", '<w:numPr><w:ilvl w:val="0"/></w:numPr>')
        + "<w:p><w:r><w:t>kept</w:t></w:r><w:del><w:r><w:delText>gone</w:delText></w:r></w:del>"
        "<w:ins><w:r><w:t> added</w:t></w:r></w:ins></w:p>"
        "<w:tbl><w:tr><w:tc>" + _p("Zimmer") + "</w:tc><w:tc>" + _p("3") + "</w:tc></w:tr></w:tbl>"
    )
    return _zip(
        {
            "word/document.xml": f"<w:document {W}><w:body>{body}</w:body></w:document>",
            "word/styles.xml": f'<w:styles {W}><w:style w:styleId="berschrift1">'
            '<w:name w:val="heading 1"/></w:style></w:styles>',
            "word/comments.xml": f'<w:comments {W}><w:comment w:author="Anna">'
            + _p("Check the rent")
            + "</w:comment></w:comments>",
        }
    )


def _slide(text: str) -> str:
    return (
        f"<p:sld {PNS}><p:cSld><p:spTree><p:sp><p:txBody>"
        f"<a:p><a:r><a:t>{text}</a:t></a:r></a:p></p:txBody></p:sp></p:spTree></p:cSld></p:sld>"
    )


def _pptx() -> bytes:
    notes = (
        f"<p:notes {PNS}><p:cSld><p:spTree>"
        '<p:sp><p:nvSpPr><p:nvPr><p:ph type="sldNum"/></p:nvPr></p:nvSpPr>'
        "<p:txBody><a:p><a:r><a:t>2</a:t></a:r></a:p></p:txBody></p:sp>"
        '<p:sp><p:nvSpPr><p:nvPr><p:ph type="body"/></p:nvPr></p:nvSpPr>'
        "<p:txBody><a:p><a:r><a:t>Say hello</a:t></a:r></a:p></p:txBody></p:sp>"
        "</p:spTree></p:cSld></p:notes>"
    )
    return _zip(
        {
            "ppt/presentation.xml": f'<p:presentation {PNS}><p:sldIdLst><p:sldId r:id="rId2"/>'
            '<p:sldId r:id="rId1"/></p:sldIdLst></p:presentation>',
            "ppt/_rels/presentation.xml.rels": f"<Relationships {RELS}>"
            '<Relationship Id="rId1" Target="slides/slide1.xml"/>'
            '<Relationship Id="rId2" Target="/ppt/slides/slide2.xml"/></Relationships>',
            "ppt/slides/slide1.xml": _slide("Second shown"),
            "ppt/slides/slide2.xml": _slide("First shown"),
            "ppt/slides/_rels/slide1.xml.rels": f"<Relationships {RELS}>"
            f'<Relationship Id="rId9" Type="{NOTES}" Target="../notesSlides/notesSlide1.xml"/>'
            "</Relationships>",
            "ppt/notesSlides/notesSlide1.xml": notes,
        }
    )


def test_a_word_document_reads_as_headings_lists_tables_and_comments() -> None:
    text = WordReader().text(_docx(), "Vertrag")
    assert text.startswith('Word document "Vertrag".')
    assert "# Mietvertrag" in text  # a German Word's heading style, by its built-in name
    assert "- Miete monatlich" in text
    assert "kept added" in text and "gone" not in text
    assert "| Zimmer | 3 |" in text
    assert "Comments:\n- Anna: Check the rent" in text


def test_slides_are_read_in_the_order_shown_with_their_notes() -> None:
    text = SlidesReader().text(_pptx(), "Deck")
    assert 'PowerPoint presentation "Deck", 2 slide(s).' in text
    assert text.index("Slide 1:\nFirst shown") < text.index("Slide 2:\nSecond shown")
    assert "Second shown\nNotes:\nSay hello" in text
    assert "Notes:\n2" not in text


def test_the_bytes_decide_what_a_file_is_not_its_name() -> None:
    readers = DocumentReaders.standard()
    assert readers.format_of(_docx(), "report.xlsx") is ArtifactFormat.DOCX
    assert readers.format_of(_pptx(), "deck.pptx") is ArtifactFormat.PPTX
    assert readers.format_of(b"%PDF-1.7", "x") is ArtifactFormat.PDF
    assert readers.format_of(b"a;b\n1;2", "data.csv") is ArtifactFormat.CSV
    assert readers.format_of(b"hello", "notes.md") is ArtifactFormat.TXT
    assert readers.format_of(b"MZ\x90\x00\x03", "tool.txt") is None
    assert readers.format_of(_zip({"x.xml": "<x/>"}), "fake.docx") is None


@pytest.mark.parametrize(
    ("data", "name"),
    [
        (b"services:\n  web:\n    image: nginx\n", "compose.yaml"),
        (b"def f():\n\treturn 1\n", "app.py"),
        (b"FROM python:3.14\n", "Dockerfile"),
        ("\ufeffK\u00fcche = 1\n".encode(), "settings.ini"),
        ("x = 1\n".encode("utf-16"), "script.ps1"),
        (b"", "empty.cfg"),
    ],
)
def test_any_text_file_is_read_whatever_it_is_called(data: bytes, name: str) -> None:
    assert DocumentReaders.standard().format_of(data, name) is ArtifactFormat.TXT


@pytest.mark.parametrize(
    ("data", "name"),
    [
        (b"\x89PNG\r\n\x1a\n\x00\x00", "picture.png"),
        (bytes(range(1, 32)) * 20 + b"some text", "blob.dat"),
        ("Gr\u00f6sse".encode("cp1252"), "notes.yaml"),  # not UTF-8, not a legacy name
    ],
)
def test_binary_files_are_not_taken_for_text(data: bytes, name: str) -> None:
    assert DocumentReaders.standard().format_of(data, name) is None


def test_a_csv_from_excel_in_windows_1252_reads_with_its_umlauts() -> None:
    readers = DocumentReaders.standard()
    artifact = _artifact(ArtifactFormat.CSV, "Kosten", "Grösse;Betrag\nKüche;12".encode("cp1252"))
    assert readers.text(artifact) == 'CSV file "Kosten":\n\nGrösse;Betrag\nKüche;12'


def test_channels_take_code_and_config_files() -> None:
    assert DocumentTypes.wanted("application/octet-stream", "main.go")
    assert DocumentTypes.wanted("text/x-python; charset=utf-8", "x")
    assert DocumentTypes.wanted("application/x-yaml", "values")
    assert DocumentTypes.wanted("", "Makefile")
    assert not DocumentTypes.wanted("application/zip", "src.zip")


def test_an_office_file_that_unpacks_too_large_is_refused_unopened() -> None:
    data = _zip({"word/document.xml": "", "word/big.xml": "\0" * (257 * 1024**2)})
    with pytest.raises(DocumentError, match="too large"):
        WordReader().text(data)


def test_the_agent_reads_a_word_document_as_text() -> None:
    block = DocumentBlock.of(_artifact(ArtifactFormat.DOCX, "Vertrag", _docx()))
    assert block["type"] == "text" and "# Mietvertrag" in block["text"]


def test_a_damaged_document_tells_the_agent_so() -> None:
    block = DocumentBlock.of(_artifact(ArtifactFormat.PPTX, "Deck", b"PK\x03\x04 broken"))
    assert "could not be read" in block["text"]


async def test_word_powerpoint_and_csv_files_are_kept() -> None:
    world, store, _ = await _setup()
    cid = await _conversation_id(world)
    keeper = DocumentKeeper(store, world.recorder, world.clock, world.ids)
    kept, refused = await keeper.keep(
        cid,
        world.alice.id,
        "web",
        [
            InboundFile(data=_docx(), name="Vertrag.DOCX", mime_type=""),
            InboundFile(data=_pptx(), name="Deck.pptx", mime_type=""),
            InboundFile(data=b"a,b", name="data.csv", mime_type=""),
            InboundFile(data=b"x", name="notes.md", mime_type=""),
            InboundFile(data=b"a: 1", name="config.yaml", mime_type=""),
            InboundFile(data=b"x", name="notes.txt", mime_type=""),
            InboundFile(data=b"\xd0\xcf\x11\xe0\x00", name="old.doc", mime_type=""),
        ],
    )
    assert [(a.title, a.format) for a in kept] == [
        ("Vertrag", ArtifactFormat.DOCX),
        ("Deck", ArtifactFormat.PPTX),
        ("data", ArtifactFormat.CSV),
        ("notes.md", ArtifactFormat.TXT),
        ("config.yaml", ArtifactFormat.TXT),
        ("notes", ArtifactFormat.TXT),
    ]
    assert refused == ["old.doc"]
    assert [a.file_name for a in kept] == [
        "Vertrag.docx",
        "Deck.pptx",
        "data.csv",
        "notes.md",
        "config.yaml",
        "notes.txt",
    ]


def _artifact(format: ArtifactFormat, title: str, data: bytes) -> Artifact:
    return Artifact(
        id="d" * 16,
        conversation_id="c",
        user_id="u",
        title=title,
        format=format,
        content=base64.b64encode(data).decode(),
        created_at=datetime(2026, 12, 16, tzinfo=UTC),
        from_person=True,
    )


def test_a_word_document_is_previewed_as_its_outline() -> None:
    view = DocumentPreview().of(_artifact(ArtifactFormat.DOCX, "Vertrag", _docx()))
    assert view.kind == "markdown" and view.text.startswith("# Mietvertrag")
    assert "| Zimmer | 3 |" in view.text


def test_a_damaged_workbook_preview_says_so() -> None:
    view = DocumentPreview().of(_artifact(ArtifactFormat.XLSX, "Bad", b"PK\x03\x04 broken"))
    assert view.kind == "text" and "cannot be previewed" in view.text
