import json
from collections.abc import Callable
from typing import Any

from aios.approvals.allow_offer import AllowOffer
from aios.channels.slack.markdown_to_mrkdwn import MarkdownToMrkdwn
from aios.config.icons_config import IconsConfig
from aios.entities.approvals.allow_scope import AllowScope
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection
from aios.entities.conversations.channel_binding import ChannelBinding

APPROVAL_ACTION_PREFIX = "aios_approval_"
BATCH_ACTION = f"{APPROVAL_ACTION_PREFIX}batch"
REVIEW_ACTION = f"{APPROVAL_ACTION_PREFIX}review"
STOP_ACTION = "aios_stop"
_MAX_SECTION = 2900  # Slack rejects section text over 3000 characters
_MAX_FIELD = 1900  # and a field over 2000
_MAX_SHOWN = 12000  # what an approval shows of its content before pointing to the console
_CODE = {PreviewFormat.JSON, PreviewFormat.YAML, PreviewFormat.CODE, PreviewFormat.DIFF}


class SlackBlocks:
    """Builds the Block Kit messages ai-os posts and reads their button values."""

    def __init__(
        self,
        converter: MarkdownToMrkdwn | None = None,
        icons: Callable[[], IconsConfig] = IconsConfig,
    ) -> None:
        self._converter = converter or MarkdownToMrkdwn()
        self._icons = icons

    def approval(self, approval: Approval) -> list[dict[str, Any]]:
        buttons = [
            {
                "type": "button",
                "action_id": f"{APPROVAL_ACTION_PREFIX}{index}",
                "text": {"type": "plain_text", "text": option[:75]},
                "value": json.dumps({"approval_id": approval.id, "answer": option}),
                **({"style": "primary"} if index == 0 else {}),
            }
            for index, option in enumerate(approval.options)
        ]
        buttons += [
            {
                "type": "button",
                "action_id": f"{APPROVAL_ACTION_PREFIX}{len(approval.options) + index}",
                "text": {"type": "plain_text", "text": AllowOffer.label(approval, scope)},
                "value": json.dumps(
                    {"approval_id": approval.id, "answer": "Yes", "allow": scope.value}
                ),
            }
            for index, scope in enumerate(AllowOffer.buttons(approval))
        ]
        shown = (
            self._preview(approval.preview)
            if approval.preview
            else [self._section(self._icons().mark("approval") + approval.question)]
        )
        return [*shown, {"type": "actions", "elements": buttons}]

    def batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> list[dict[str, Any]]:
        """Several approvals waiting here, as one "approve all": each is still shown
        above, to review one by one."""
        lines = "\n".join(f"• {self._escape(a.question.splitlines()[0])[:200]}" for a in approvals)
        value = json.dumps({"batch_id": batch.id})
        return [
            self._section(
                f"{self._icons().mark('approval')}*{len(approvals)} approvals waiting here*"
                f"\n{lines}"
            ),
            {
                "type": "actions",
                "elements": [
                    {
                        "type": "button",
                        "action_id": BATCH_ACTION,
                        "text": {"type": "plain_text", "text": f"Approve all ({len(approvals)})"},
                        "value": value,
                        "style": "primary",
                    },
                    {
                        "type": "button",
                        "action_id": REVIEW_ACTION,
                        "text": {"type": "plain_text", "text": "Review each"},
                        "value": value,
                    },
                ],
            },
        ]

    def note(self, text: str) -> list[dict[str, Any]]:
        return [self._section(text)]

    def answered(self, question: str, answer: str, user_id: str) -> list[dict[str, Any]]:
        return [self._section(f"{question}\n→ *{answer}* (<@{user_id}>)")]

    def answered_in(
        self, blocks: list[dict[str, Any]], answer: str, user_id: str
    ) -> list[dict[str, Any]]:
        """The approval as it was shown, its buttons replaced by the answer."""
        kept = [b for b in blocks if b.get("type") != "actions"]
        return [*kept, self._section(f"→ *{answer}* (<@{user_id}>)")]

    def _preview(self, preview: ApprovalPreview) -> list[dict[str, Any]]:
        blocks = [self._section(f"{self._icons().mark('approval')}*{self._escape(preview.title)}*")]
        if preview.fields:
            blocks.append(
                {
                    "type": "section",
                    "fields": [
                        {
                            "type": "mrkdwn",
                            "text": f"*{self._escape(f.label)}*\n{self._escape(f.value)}"[
                                :_MAX_FIELD
                            ],
                        }
                        for f in preview.fields[:10]
                    ],
                }
            )
        budget = _MAX_SHOWN
        for section in preview.sections:
            if section.label:
                blocks.append(self._context(f"*{self._escape(section.label)}*"))
            text = self._content(section)
            if len(text) > budget:
                text = text[:budget]
                cut = True
            else:
                cut = False
            budget -= len(text)
            blocks.extend(self._chunks(text, section.format in _CODE))
            if cut or budget <= 0:
                blocks.append(self._context("_… the rest is shown in the web console._"))
                break
        return blocks

    def _content(self, section: PreviewSection) -> str:
        if section.format is PreviewFormat.MARKDOWN:
            return self._converter.convert(section.body)
        if section.format is PreviewFormat.HTML:
            return f"_An HTML page ({len(section.body)} characters), shown in the web console._"
        if section.format in (PreviewFormat.IMAGE, PreviewFormat.FILE):
            return "_A picture or document, shown in the web console._"
        if section.format in _CODE:
            return section.body.replace("```", "ˋˋˋ")
        return self._escape(section.body)

    def _chunks(self, text: str, code: bool) -> list[dict[str, Any]]:
        size = _MAX_SECTION - 8 if code else _MAX_SECTION
        pieces = [text[i : i + size] for i in range(0, len(text), size)] or [""]
        return [self._section(f"```{p}```" if code else p) for p in pieces if p.strip()]

    @staticmethod
    def _context(text: str) -> dict[str, Any]:
        return {"type": "context", "elements": [{"type": "mrkdwn", "text": text[:_MAX_SECTION]}]}

    @staticmethod
    def _escape(text: str) -> str:
        return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    def status(self, lines: list[str], running: bool) -> list[dict[str, Any]]:
        icons = self._icons()
        head = f"{icons.mark('working')}Working…" if running else f"{icons.mark('done')}Done"
        blocks: list[dict[str, Any]] = [self._section("\n".join([head, *lines]))]
        if running:
            blocks.append(
                {
                    "type": "actions",
                    "elements": [
                        {
                            "type": "button",
                            "action_id": STOP_ACTION,
                            "text": {"type": "plain_text", "text": "Stop"},
                            "style": "danger",
                        }
                    ],
                }
            )
        return blocks

    @staticmethod
    def read_approval_value(value: str) -> tuple[str, str]:
        data = json.loads(value)
        return str(data["approval_id"]), str(data["answer"])

    @staticmethod
    def read_allow(value: str) -> AllowScope | None:
        """The "allow from now on" a button carries, if it carries one."""
        scope = json.loads(value).get("allow")
        return AllowScope(scope) if scope in {s.value for s in AllowScope} else None

    @staticmethod
    def read_batch(value: str) -> str | None:
        batch_id = json.loads(value).get("batch_id")
        return str(batch_id) if batch_id else None

    @staticmethod
    def binding_of(channel_id: str, message: dict[str, Any]) -> ChannelBinding:
        """The conversation a posted message belongs to (its thread, or itself)."""
        thread = message.get("thread_ts") or message["ts"]
        return ChannelBinding(channel="slack", address=channel_id, thread=thread)

    @staticmethod
    def _section(text: str) -> dict[str, Any]:
        return {"type": "section", "text": {"type": "mrkdwn", "text": text[:_MAX_SECTION]}}
