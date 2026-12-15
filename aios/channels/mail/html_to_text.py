import re
from html.parser import HTMLParser

SKIPPED = {"script", "style", "head", "title", "template", "noscript"}
BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "blockquote"}
VOID = {"br", "img", "hr", "meta", "link", "input", "area", "base", "col", "source", "wbr"}
HIDDEN = re.compile(
    r"display\s*:\s*none|visibility\s*:\s*hidden|font-size\s*:\s*0(?![.\d])"
    r"|max-height\s*:\s*0(?![.\d])|opacity\s*:\s*0(?![.\d])",
    re.IGNORECASE,
)


class HtmlToText(HTMLParser):
    """The text a person sees in an HTML mail. Hidden text (`display:none`, the
    `hidden` attribute, zero size, zero opacity), scripts and styles are dropped:
    they are where a mail hides words meant for a machine rather than the reader."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self._parts: list[str] = []
        self._stack: list[bool] = []
        """Per open element: whether it hides what is inside it."""

    @classmethod
    def convert(cls, html: str) -> str:
        parser = cls()
        parser.feed(html)
        parser.close()
        text = "".join(parser._parts)
        text = re.sub(r"[ \t\r\f\v]+", " ", text)
        text = re.sub(r" *\n *", "\n", text)
        return re.sub(r"\n{3,}", "\n\n", text).strip()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = dict(attrs)
        hides = (
            tag in SKIPPED
            or "hidden" in values
            or values.get("aria-hidden") == "true"
            or bool(HIDDEN.search(values.get("style") or ""))
        )
        if tag in BLOCK and not self._hidden():
            self._parts.append("\n")
        if tag not in VOID:
            self._stack.append(hides)

    def handle_endtag(self, tag: str) -> None:
        if tag in VOID:
            return
        if self._stack:
            self._stack.pop()
        if tag in BLOCK and not self._hidden():
            self._parts.append("\n")

    def handle_data(self, data: str) -> None:
        if not self._hidden():
            self._parts.append(data)

    def _hidden(self) -> bool:
        return any(self._stack)
