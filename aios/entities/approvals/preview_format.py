from enum import StrEnum


class PreviewFormat(StrEnum):
    """How a section of an approval's preview is shown. `html` is shown offline in a
    sandbox (no scripts, nothing fetched); `image` is a `data:` URL; `file` names a
    picture or document of the approval's conversation (`aios:image/<id>`,
    `aios:artifact/<id>`), which the console fetches; `diff` is a unified diff."""

    TEXT = "text"
    MARKDOWN = "markdown"
    HTML = "html"
    JSON = "json"
    YAML = "yaml"
    CODE = "code"
    IMAGE = "image"
    FILE = "file"
    DIFF = "diff"
