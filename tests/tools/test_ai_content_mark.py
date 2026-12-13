from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.tools.ai_content_mark import HTML_MARK, MARKDOWN_MARK, AiContentMark

MARK = AiContentMark()


def test_a_page_gets_the_meta_tags_in_its_head() -> None:
    page = '<!doctype html><html lang="en"><head><title>R</title></head><body>x</body></html>'
    marked = MARK.mark(ArtifactFormat.HTML, page)
    assert marked.index(HTML_MARK) == page.index("<head>") + len("<head>")
    assert marked.replace(HTML_MARK, "") == page


def test_a_page_without_head_gets_one() -> None:
    marked = MARK.mark(ArtifactFormat.HTML, "<html><body>x</body></html>")
    assert marked == f"<html><head>{HTML_MARK}</head><body>x</body></html>"


def test_a_fragment_gets_the_tags_in_front() -> None:
    assert MARK.mark(ArtifactFormat.HTML, "<p>x</p>") == HTML_MARK + "<p>x</p>"


def test_markdown_gets_a_comment_and_nothing_is_marked_twice() -> None:
    once = MARK.mark(ArtifactFormat.MARKDOWN, "# Week")
    assert once == MARKDOWN_MARK + "# Week"
    assert MARK.mark(ArtifactFormat.MARKDOWN, once) == once
    page = MARK.mark(ArtifactFormat.HTML, "<head></head>")
    assert MARK.mark(ArtifactFormat.HTML, page) == page
