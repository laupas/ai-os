from datetime import UTC, datetime

from aios.approvals.document_yaml import DocumentYaml
from aios.approvals.tool_input_preview import ToolInputPreview
from aios.channels.slack.slack_blocks import SlackBlocks
from aios.channels.teams.teams_cards import TeamsCards
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection
from aios.entities.conversations.channel_binding import ChannelBinding

POST = "I built my own assistant.\n\nIt runs at home.\n" + "More. " * 40


def test_a_tool_input_is_laid_out_in_full() -> None:
    preview = ToolInputPreview.of(
        "Allow linkedin create post?",
        {"text": POST, "visibility": "PUBLIC", "draft": False, "tags": ["ai", "os"]},
    )
    assert [(f.label, f.value) for f in preview.fields] == [
        ("Visibility", "PUBLIC"),
        ("Draft", "no"),
        ("Tags", "ai, os"),
    ]
    assert preview.sections == [PreviewSection(format=PreviewFormat.TEXT, body=POST, label="Text")]
    assert POST in preview.text()


def test_the_format_is_guessed_from_the_text() -> None:
    assert ToolInputPreview.format_of("# Title\n\n- a\n- b") is PreviewFormat.MARKDOWN
    assert ToolInputPreview.format_of("<!doctype html><p>hi</p>") is PreviewFormat.HTML
    assert ToolInputPreview.format_of('{"a": 1}') is PreviewFormat.JSON
    assert ToolInputPreview.format_of("data:image/png;base64,AAAA") is PreviewFormat.IMAGE
    assert ToolInputPreview.format_of("Hello\nthere") is PreviewFormat.TEXT


def test_nested_input_becomes_json_and_names_read_well() -> None:
    preview = ToolInputPreview.of("Allow x?", {"filePath": "/a", "body": {"k": [1, {"z": 2}]}})
    assert preview.fields == [PreviewField(label="File path", value="/a")]
    assert preview.sections[0].format is PreviewFormat.JSON
    assert ToolInputPreview.tool_title("mcp__linkedin__create_post") == "linkedin create post"


def test_a_document_reads_as_yaml_with_text_blocks() -> None:
    shown = DocumentYaml.dump({"id": "a", "prompt": "Line one\nLine two"})
    assert shown == "id: a\nprompt: |-\n  Line one\n  Line two"


def _approval(preview: ApprovalPreview) -> Approval:
    return Approval(
        id="a1",
        conversation_id="c",
        binding=ChannelBinding(channel="slack", address="C1", thread="1.0"),
        question=preview.text(),
        options=["Yes", "No"],
        preview=preview,
        created_at=datetime.now(UTC),
    )


PREVIEW = ApprovalPreview(
    title="Post to webhook n8n?",
    fields=[PreviewField(label="About", value="the <n8n> flow")],
    sections=[
        PreviewSection(format=PreviewFormat.JSON, body='{\n  "text": "hi"\n}'),
        PreviewSection(format=PreviewFormat.HTML, body="<p>page</p>", label="Page"),
    ],
)


def test_slack_shows_the_preview_and_keeps_it_when_answered() -> None:
    blocks = SlackBlocks()
    shown = blocks.approval(_approval(PREVIEW))
    assert shown[0]["text"]["text"] == ":raised_hand: *Post to webhook n8n?*"
    assert shown[1]["fields"][0]["text"] == "*About*\nthe &lt;n8n&gt; flow"
    assert shown[2]["text"]["text"] == '```{\n  "text": "hi"\n}```'
    assert "web console" in shown[4]["text"]["text"]
    assert shown[-1]["type"] == "actions"
    answered = blocks.answered_in(shown, "Yes", "U1")
    assert all(b["type"] != "actions" for b in answered)
    assert answered[-1]["text"]["text"] == "→ *Yes* (<@U1>)"


def test_slack_cuts_what_is_too_long_and_says_so() -> None:
    long = ApprovalPreview(title="t", sections=[PreviewSection(body="x" * 20000)])
    shown = SlackBlocks().approval(_approval(long))
    assert sum(len(b["text"]["text"]) for b in shown if b["type"] == "section") < 13000
    assert "web console" in shown[-2]["elements"][0]["text"]


def test_teams_shows_fields_and_code_lines() -> None:
    card = TeamsCards().approval(_approval(PREVIEW))
    body = card["body"]
    assert body[0]["text"] == "✋ Post to webhook n8n?"
    assert body[1] == {"type": "FactSet", "facts": [{"title": "About", "value": "the <n8n> flow"}]}
    lines = [i["text"] for i in body[2]["items"]]
    assert lines == ["{", '  "text": "hi"', "}"]
    assert card["actions"][0]["data"]["question"] == "Post to webhook n8n?"


def test_the_plain_question_names_what_cannot_be_shown_as_text() -> None:
    text = PREVIEW.text()
    assert text.startswith("Post to webhook n8n?\n\nAbout: the <n8n> flow")
    assert "an HTML page of 11 characters" in text


def test_files_of_the_conversation_are_shown_after_the_text() -> None:
    preview = ToolInputPreview.of(
        "Post?",
        {
            "image_url": "aios:artifact/0123456789abcdef",
            "text": POST,
            "more_images": ["aios:image/fedcba9876543210"],
            "link": "aios:image/not-a-reference",
        },
    )
    assert [(s.format, s.body, s.label) for s in preview.sections] == [
        (PreviewFormat.TEXT, POST, "Text"),
        (PreviewFormat.FILE, "aios:artifact/0123456789abcdef", "Image url"),
        (PreviewFormat.FILE, "aios:image/fedcba9876543210", "More images"),
    ]
    assert "aios:artifact/0123456789abcdef (shown in the web console)" in preview.text()
