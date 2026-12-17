from urllib.parse import quote


class SourceLink:
    """A document's link: a source's `link_base` plus its path in the source, each
    segment percent-encoded. Only http(s) bases make a link."""

    @staticmethod
    def of(base: str | None, relative: str) -> str | None:
        if not base or not base.lower().startswith(("https://", "http://")):
            return None
        return base.rstrip("/") + "/" + "/".join(quote(p) for p in relative.split("/"))
