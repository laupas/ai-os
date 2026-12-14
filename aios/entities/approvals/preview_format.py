from enum import StrEnum


class PreviewFormat(StrEnum):
    """How a section of an approval's preview is shown. `html` is shown offline in a
    sandbox (no scripts, nothing fetched); `image` is a `data:` URL."""

    TEXT = "text"
    MARKDOWN = "markdown"
    HTML = "html"
    JSON = "json"
    YAML = "yaml"
    CODE = "code"
    IMAGE = "image"
