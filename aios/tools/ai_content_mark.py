import re

from aios.entities.artifacts.artifact_format import ArtifactFormat

GENERATOR = "ai-os (AI-generated)"
HTML_MARK = (
    f'<meta name="generator" content="{GENERATOR}">'
    '<meta name="ai-generated" content="true">'
    '<meta name="digital-source-type" '
    'content="http://cv.iptc.org/newscodes/digitalsourcetype/trainedAlgorithmicMedia">'
)
MARKDOWN_MARK = f"<!-- {GENERATOR} -->\n"
HEAD = re.compile(r"<head(\s[^>]*)?>", re.IGNORECASE)
HTML = re.compile(r"<html(\s[^>]*)?>", re.IGNORECASE)


class AiContentMark:
    """Marks a document an agent wrote as AI-generated in a machine-readable way
    (EU AI Act, Art. 50(2)): meta tags in a page (with IPTC's digital source type),
    a comment at the top of markdown. The mark travels with the file wherever it
    goes, downloaded or uploaded to Slack."""

    def mark(self, format: ArtifactFormat, content: str) -> str:
        if not format.is_text:
            return content  # a picture is marked by `AiImageMark`; a PDF is a person's
        if format is ArtifactFormat.MARKDOWN:
            return content if content.startswith(MARKDOWN_MARK) else MARKDOWN_MARK + content
        if 'name="ai-generated"' in content:
            return content
        for tag in (HEAD, HTML):
            found = tag.search(content)
            if found:
                at = found.end()
                inserted = HTML_MARK if tag is HEAD else f"<head>{HTML_MARK}</head>"
                return content[:at] + inserted + content[at:]
        return HTML_MARK + content
