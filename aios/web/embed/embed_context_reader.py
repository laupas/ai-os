import json
from typing import Any

from aiohttp import web
from jsonschema import Draft202012Validator

from aios.entities.conversations.conversation_context import ConversationContext
from aios.entities.embeds.embed import Embed

MAX_BYTES = 4096


class EmbedContextReader:
    """What a new conversation of an embedded chat knows about where it is: the
    embed's `static` metadata, and of the values the page gave (`page`) only those
    its `fields` declare, checked against that schema and at most a few KiB. A
    value that does not fit is refused (400) rather than dropped quietly, so the
    page's author sees the mistake."""

    def read(
        self, embed: Embed, page: dict[str, Any], visitor: str | None = None
    ) -> ConversationContext:
        declared = set(embed.metadata.fields.get("properties", {}))
        kept = {k: v for k, v in page.items() if k in declared}
        errors = sorted(
            Draft202012Validator(embed.metadata.fields).iter_errors(kept), key=lambda e: e.path
        )
        if errors:
            where = ".".join(str(p) for p in errors[0].absolute_path) or "metadata"
            raise web.HTTPBadRequest(text=f"{where}: {errors[0].message}")
        if len(json.dumps(kept, ensure_ascii=False).encode()) > MAX_BYTES:
            raise web.HTTPBadRequest(text=f"the page's metadata is over {MAX_BYTES} bytes")
        return ConversationContext(
            source=f"the embedded chat {embed.title} ({embed.id})",
            settings=dict(embed.metadata.static),
            page=kept,
            visitor=visitor,
        )
