from collections.abc import Callable
from typing import Any

from aios.approvals.allow_offer import AllowOffer
from aios.channels.teams.teams_emoji import TeamsEmoji
from aios.config.icons_config import IconsConfig
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection

ACTION = "aios"
APPROVAL = "approval"
BATCH = "batch"
STOP = "stop"
_MAX_SHOWN = 12000  # Teams refuses cards over about 28 KB
_CODE = {PreviewFormat.JSON, PreviewFormat.YAML, PreviewFormat.CODE, PreviewFormat.DIFF}


class TeamsCards:
    """Builds the Adaptive Cards ai-os posts. A button press comes back as a message
    activity whose `value` is the button's data, marked with `aios`."""

    def __init__(
        self, emoji: TeamsEmoji | None = None, icons: Callable[[], IconsConfig] = IconsConfig
    ) -> None:
        self._emoji = emoji or TeamsEmoji()
        self._icons = icons

    def _icon(self, name: str) -> str:
        return self._emoji.convert(self._icons().mark(name))

    def approval(self, approval: Approval) -> dict[str, Any]:
        actions = [
            {
                "type": "Action.Submit",
                "title": option[:75],
                "data": {
                    ACTION: APPROVAL,
                    "approval_id": approval.id,
                    "answer": option,
                    "question": approval.preview.title if approval.preview else approval.question,
                },
                **({"style": "positive"} if index == 0 else {}),
            }
            for index, option in enumerate(approval.options)
        ]
        title = approval.preview.title if approval.preview else approval.question
        actions += [
            {
                "type": "Action.Submit",
                "title": AllowOffer.label(approval, scope),
                "data": {
                    ACTION: APPROVAL,
                    "approval_id": approval.id,
                    "answer": "Yes",
                    "allow": scope.value,
                    "label": AllowOffer.label(approval, scope),
                    "question": title,
                },
            }
            for scope in AllowOffer.buttons(approval)
        ]
        body = (
            self._preview(approval.preview)
            if approval.preview
            else [self._text(self._icon("approval") + approval.question)]
        )
        return self._card(body, actions)

    def batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> dict[str, Any]:
        """Several approvals waiting here as one "approve all"; each is shown above."""
        question = f"{len(approvals)} approvals waiting here"
        lines = "\n".join(f"- {a.question.splitlines()[0][:200]}" for a in approvals)
        data = {ACTION: BATCH, "batch_id": batch.id, "question": question}
        return self._card(
            [self._text(self._icon("approval") + f"**{question}**"), self._text(lines)],
            [
                {
                    "type": "Action.Submit",
                    "title": f"Approve all ({len(approvals)})",
                    "data": data,
                    "style": "positive",
                },
                {"type": "Action.Submit", "title": "Review each", "data": {**data, "review": True}},
            ],
        )

    def answered(self, question: str, answer: str, by: str) -> dict[str, Any]:
        return self._card([self._text(question), self._text(f"→ **{answer}** ({by})")], [])

    def status(self, lines: list[str], running: bool) -> dict[str, Any]:
        head = f"{self._icon('working')}Working…" if running else f"{self._icon('done')}Done"
        body = [self._text(head, bold=True), *(self._text(line) for line in lines)]
        stop = {
            "type": "Action.Submit",
            "title": "Stop",
            "style": "destructive",
            "data": {ACTION: STOP},
        }
        return self._card(body, [stop] if running else [])

    def _preview(self, preview: ApprovalPreview) -> list[dict[str, Any]]:
        body = [self._text(self._icon("approval") + preview.title, bold=True)]
        if preview.fields:
            facts = [{"title": f.label, "value": f.value} for f in preview.fields]
            body.append({"type": "FactSet", "facts": facts})
        budget = _MAX_SHOWN
        for section in preview.sections:
            items = [self._text(section.label, bold=True)] if section.label else []
            text = self._content(section)
            cut = len(text) > budget
            text = text[:budget]
            budget -= len(text)
            if section.format in _CODE:
                diff = section.format is PreviewFormat.DIFF
                items.extend(self._code_line(line, diff) for line in text.splitlines() or [""])
            else:
                items.append(self._text(text))
            body.append({"type": "Container", "style": "emphasis", "items": items})
            if cut or budget <= 0:
                body.append(self._text("_… the rest is shown in the web console._"))
                break
        return body

    @staticmethod
    def _content(section: PreviewSection) -> str:
        if section.format is PreviewFormat.HTML:
            return f"_An HTML page ({len(section.body)} characters), shown in the web console._"
        if section.format in (PreviewFormat.IMAGE, PreviewFormat.FILE):
            return "_A picture or document, shown in the web console._"
        if section.format is PreviewFormat.MARKDOWN or section.format in _CODE:
            return section.body
        # Teams joins single line breaks in a text block; plain text keeps its own.
        return section.body.replace("\r\n", "\n").replace("\n", "\n\n")

    @staticmethod
    def _code_line(line: str, diff: bool = False) -> dict[str, Any]:
        """One line of code; a text block of its own keeps the line breaks, and a
        no-break space the indentation, which Teams would otherwise collapse. In a
        diff, added lines are green and removed ones red."""
        shown = line.replace(" ", "\u00a0") or "\u00a0"
        color = {"+": "Good", "-": "Attention"}.get(line[:1]) if diff else None
        return {
            **({"color": color} if color else {}),
            "type": "TextBlock",
            "text": shown,
            "wrap": True,
            "fontType": "Monospace",
            "spacing": "None",
            "size": "Small",
        }

    @staticmethod
    def read_action(value: Any) -> dict[str, Any] | None:
        """The data of an ai-os button, or None for anything else."""
        if isinstance(value, dict) and value.get(ACTION) in {APPROVAL, BATCH, STOP}:
            return value
        return None

    @staticmethod
    def _card(body: list[dict[str, Any]], actions: list[dict[str, Any]]) -> dict[str, Any]:
        return {
            "type": "AdaptiveCard",
            "$schema": "http://adaptivecards.io/schemas/adaptive-card.json",
            "version": "1.4",
            "body": body,
            "actions": actions,
        }

    @staticmethod
    def _text(text: str, bold: bool = False) -> dict[str, Any]:
        block: dict[str, Any] = {"type": "TextBlock", "text": text, "wrap": True}
        if bold:
            block["weight"] = "Bolder"
        return block
