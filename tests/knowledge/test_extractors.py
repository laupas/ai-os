import pytest

from aios.knowledge.chunker import Chunker
from aios.knowledge.docx_extractor import DocxExtractor
from aios.knowledge.extracted_unit import ExtractedUnit
from aios.knowledge.markdown_extractor import MarkdownExtractor
from aios.knowledge.pdf_extractor import PdfExtractor
from aios.knowledge.plain_text_extractor import PlainTextExtractor
from tests.knowledge.documents import Documents


def test_a_pdf_is_read_page_by_page() -> None:
    data = Documents.pdf(["Scope of the SOP", "Deviations are reported within 24 hours"])
    units = PdfExtractor().extract(data)
    assert [(u.page, u.text) for u in units] == [
        (1, "Scope of the SOP"),
        (2, "Deviations are reported within 24 hours"),
    ]


def test_a_pdf_without_text_is_refused_with_a_reason() -> None:
    with pytest.raises(ValueError, match="no text"):
        PdfExtractor().extract(Documents.pdf([""]))


def test_bytes_are_checked_whatever_the_name_says() -> None:
    assert PdfExtractor().looks_right(Documents.pdf(["x"]))
    assert not PdfExtractor().looks_right(b"PK\x03\x04 not a pdf")
    assert DocxExtractor().looks_right(Documents.docx([(None, "x")]))
    assert not DocxExtractor().looks_right(Documents.pdf(["x"]))
    assert not MarkdownExtractor().looks_right(b"\x00\x01binary")
    assert not PlainTextExtractor().looks_right(b"\xff\xfe\xfa")


def test_a_word_file_is_read_section_by_section() -> None:
    data = Documents.docx(
        [
            (None, "Intro before any heading"),
            ("Heading1", "1 Purpose"),
            (None, "Why the SOP exists."),
            ("Heading1", "2 Procedure"),
            (None, "Report the deviation."),
            (None, "Then assess it."),
        ]
    )
    units = DocxExtractor().extract(data)
    assert [u.section for u in units] == [None, "1 Purpose", "2 Procedure"]
    assert units[2].text == "2 Procedure\nReport the deviation.\nThen assess it."


def test_markdown_is_read_by_heading_and_ignores_headings_in_code() -> None:
    text = "---\ntitle: x\n---\nIntro\n\n# One\nfirst\n```\n# not a heading\n```\n## Two\nsecond\n"
    units = MarkdownExtractor().extract(text.encode())
    assert [u.section for u in units] == [None, "One", "Two"]
    assert "# not a heading" in units[1].text
    assert "title: x" not in units[0].text


def test_a_long_unit_is_cut_into_overlapping_passages_that_keep_its_page() -> None:
    sentences = " ".join(f"Sentence number {i} says something." for i in range(80))
    chunks = Chunker(size=300, overlap=50).chunks([ExtractedUnit(text=sentences, page=7)])
    assert len(chunks) > 3
    assert all(c.page == 7 for c in chunks)
    assert all(len(c.text) <= 310 for c in chunks)
    # Each passage starts with the end of the one before.
    assert chunks[0].text[-20:].split()[-1] in chunks[1].text[:80]


def test_short_units_stay_whole_and_separate() -> None:
    chunks = Chunker().chunks(
        [ExtractedUnit(text="a", section="A"), ExtractedUnit(text="b", section="B")]
    )
    assert [(c.text, c.section) for c in chunks] == [("a", "A"), ("b", "B")]
