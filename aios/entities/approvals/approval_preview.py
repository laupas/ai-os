from pydantic import BaseModel

from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection

_TEXT_LIMIT = 6000


class ApprovalPreview(BaseModel):
    """What an approval is about, for a channel that can show more than text: a
    title (the question), short facts and the content itself."""

    title: str
    fields: list[PreviewField] = []
    sections: list[PreviewSection] = []

    def text(self) -> str:
        """The plain-text question for channels that show nothing else."""
        parts = [self.title]
        if self.fields:
            parts.append("\n".join(f"{f.label}: {f.value}" for f in self.fields))
        for section in self.sections:
            head = f"{section.label}:\n" if section.label else ""
            if section.format is PreviewFormat.IMAGE:
                parts.append(f"{head}(an image, shown in the web console)")
            elif section.format is PreviewFormat.FILE:
                parts.append(f"{head}{section.body} (shown in the web console)")
            elif section.format is PreviewFormat.HTML:
                parts.append(f"{head}(an HTML page of {len(section.body)} characters)")
            else:
                parts.append(head + section.body)
        text = "\n\n".join(parts)
        return text if len(text) <= _TEXT_LIMIT else text[: _TEXT_LIMIT - 1] + "…"
