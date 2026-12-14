import difflib
from typing import Any

from aios.approvals.document_yaml import DocumentYaml
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection


class DocumentDiff:
    """What a save or delete does to a document, as a human approves it: what
    changes, like a commit in the git view, and the whole document as it will be."""

    @staticmethod
    def change(old: Any, new: Any) -> tuple[PreviewField, list[PreviewSection]]:
        if new is None:
            gone = DocumentYaml.dump(old) if old else ""
            sections = [PreviewSection(format=PreviewFormat.YAML, body=gone, label="Deleted")]
            return PreviewField(label="Change", value="deleted"), sections if old else []
        whole = DocumentYaml.dump(new)
        if old is None:
            return PreviewField(label="Change", value="new"), [
                PreviewSection(format=PreviewFormat.YAML, body=whole)
            ]
        before = DocumentYaml.dump(old)
        if before == whole:
            return PreviewField(label="Change", value="none, it is the same"), [
                PreviewSection(format=PreviewFormat.YAML, body=whole)
            ]
        lines = list(
            difflib.unified_diff(
                before.splitlines(), whole.splitlines(), "before", "after", n=3, lineterm=""
            )
        )[2:]
        added = sum(1 for line in lines if line.startswith("+"))
        removed = sum(1 for line in lines if line.startswith("-"))
        return PreviewField(label="Change", value=f"+{added} −{removed} lines"), [
            PreviewSection(format=PreviewFormat.DIFF, body="\n".join(lines), label="Changes"),
            PreviewSection(format=PreviewFormat.YAML, body=whole, label="Whole document"),
        ]
