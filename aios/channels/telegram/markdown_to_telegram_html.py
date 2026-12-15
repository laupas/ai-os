import html
import re

CODE_BLOCK = re.compile(r"```[^\n`]*\n?(.*?)```", re.DOTALL)
INLINE_CODE = re.compile(r"`([^`\n]+)`")
LINK = re.compile(r"\[([^\]\n]+)\]\((https?://[^)\s]+)\)")
BOLD = re.compile(r"\*\*(.+?)\*\*|__(.+?)__")
ITALIC = re.compile(
    r"(?<![\w*])\*(?!\s)([^*\n]+?)\*(?![\w*])|(?<![\w_])_(?!\s)([^_\n]+?)_(?![\w_])"
)
HEADING = re.compile(r"^#{1,6}\s+(.+)$", re.MULTILINE)


class MarkdownToTelegramHtml:
    """The Markdown agents write as Telegram's HTML: bold, italic, code, code
    blocks, links and headings (as bold). Everything is escaped first, so a `<` in
    the text can never become a tag; code is kept out of the other rules."""

    def convert(self, text: str) -> str:
        kept: list[str] = []

        def keep(fragment: str) -> str:
            kept.append(fragment)
            return f"\x00{len(kept) - 1}\x00"

        text = CODE_BLOCK.sub(lambda m: keep(f"<pre>{html.escape(m.group(1))}</pre>"), text)
        text = INLINE_CODE.sub(lambda m: keep(f"<code>{html.escape(m.group(1))}</code>"), text)
        text = LINK.sub(
            lambda m: keep(
                f'<a href="{html.escape(m.group(2), quote=True)}">{html.escape(m.group(1))}</a>'
            ),
            text,
        )
        text = html.escape(text, quote=False)
        text = HEADING.sub(r"<b>\1</b>", text)
        text = BOLD.sub(lambda m: f"<b>{m.group(1) or m.group(2)}</b>", text)
        text = ITALIC.sub(lambda m: f"<i>{m.group(1) or m.group(2)}</i>", text)
        return re.sub("\x00(\\d+)\x00", lambda m: kept[int(m.group(1))], text)
