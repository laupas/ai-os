import json
import re
from typing import Any

from aios.conversations.conversation_files import REFERENCE
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection

_SHORT = 120
_HTML = re.compile(
    r"<(!doctype|html|body|head|div|p|table|span|h[1-6]|ul|ol|br|img|section|style|svg)\b",
    re.IGNORECASE,
)
_MARKDOWN = re.compile(
    r"^(#{1,6} |[-*+] |\d+\. |```|> |\|)|\*\*[^*]+\*\*|\[[^\]]+\]\([^)]+\)", re.MULTILINE
)
_IMAGE = re.compile(r"^data:image/(png|jpeg|gif|webp|svg\+xml);base64,", re.IGNORECASE)


class ToolInputPreview:
    """Lays out a tool's input for an approval: short values as fields, long text in
    full as sections in the format it looks like, anything else as JSON. A picture
    or document of the conversation, named by its reference, is shown after the
    text, as the console fetches it."""

    @classmethod
    def of(cls, title: str, tool_input: dict[str, Any]) -> ApprovalPreview:
        fields: list[PreviewField] = []
        sections: list[PreviewSection] = []
        files: list[PreviewSection] = []
        rest: dict[str, Any] = {}
        for key, value in tool_input.items():
            if value is None or value == "" or value == [] or value == {}:
                continue
            label = cls.label(key)
            named = cls._references(value)
            if named:
                files.extend(
                    PreviewSection(format=PreviewFormat.FILE, body=r, label=label) for r in named
                )
            elif isinstance(value, bool):
                fields.append(PreviewField(label=label, value="yes" if value else "no"))
            elif isinstance(value, int | float):
                fields.append(PreviewField(label=label, value=str(value)))
            elif isinstance(value, str):
                if len(value) <= _SHORT and "\n" not in value and not _IMAGE.match(value):
                    fields.append(PreviewField(label=label, value=value))
                else:
                    sections.append(cls.section(value, label))
            elif cls._short_list(value):
                fields.append(PreviewField(label=label, value=", ".join(map(str, value))))
            else:
                rest[key] = value
        if rest:
            body = json.dumps(rest, ensure_ascii=False, indent=2)
            sections.append(PreviewSection(format=PreviewFormat.JSON, body=body))
        return ApprovalPreview(title=title, fields=fields, sections=[*sections, *files])

    @classmethod
    def section(cls, text: str, label: str = "") -> PreviewSection:
        """`text` as a section in the format it looks like."""
        return PreviewSection(format=cls.format_of(text), body=cls._pretty(text), label=label)

    @staticmethod
    def format_of(text: str) -> PreviewFormat:
        stripped = text.strip()
        if _IMAGE.match(stripped):
            return PreviewFormat.IMAGE
        if stripped.startswith("<") and _HTML.search(stripped):
            return PreviewFormat.HTML
        if stripped[:1] in "{[":
            try:
                json.loads(stripped)
                return PreviewFormat.JSON
            except ValueError:
                pass
        return PreviewFormat.MARKDOWN if _MARKDOWN.search(text) else PreviewFormat.TEXT

    @staticmethod
    def tool_title(tool_name: str) -> str:
        """`mcp__linkedin__create_post` as `linkedin create post`; a built-in tool's
        name as it is."""
        parts = tool_name.split("__", 2)
        if len(parts) == 3 and parts[0] == "mcp":
            return f"{parts[1]} {parts[2].replace('_', ' ')}"
        return tool_name

    @staticmethod
    def label(key: str) -> str:
        """`file_path` or `filePath` as `File path`."""
        words = re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", key).replace("_", " ").replace("-", " ")
        words = " ".join(words.split()).lower()
        return words[:1].upper() + words[1:]

    @staticmethod
    def _pretty(text: str) -> str:
        stripped = text.strip()
        if stripped[:1] in "{[":
            try:
                return json.dumps(json.loads(stripped), ensure_ascii=False, indent=2)
            except ValueError:
                pass
        return text

    @staticmethod
    def _references(value: Any) -> list[str]:
        """The file references `value` is, alone or as a list of nothing else."""
        values = value if isinstance(value, list) else [value]
        found = [v.strip() for v in values if isinstance(v, str) and REFERENCE.fullmatch(v.strip())]
        return found if found and len(found) == len(values) else []

    @staticmethod
    def _short_list(value: Any) -> bool:
        return (
            isinstance(value, list)
            and all(isinstance(v, str | int | float) and not isinstance(v, bool) for v in value)
            and len(", ".join(map(str, value))) <= _SHORT * 2
        )
