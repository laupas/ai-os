from pydantic import BaseModel

from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.conversations.message import Message


class ConversationEvent(BaseModel):
    """Something that happened in a conversation, for whoever is watching it live.

    `kind` is `message` (`message` was recorded), `progress` (the agent started
    doing `text`), `delta` (the agent wrote `text`; `restart` means a new reply
    began and what was streamed so far is superseded), `done` (the turn ended) or
    `approval` (a question `approval_id` with `options` and maybe a `preview`, which
    may be answered by speaking when `voice_answerable`).
    """

    conversation_id: str
    kind: str
    text: str = ""
    restart: bool = False
    message: Message | None = None
    approval_id: str | None = None
    options: list[str] = []
    preview: ApprovalPreview | None = None
    voice_answerable: bool = False
    configuration: bool = False
    """An approval of a configuration change: never part of an "approve all"."""
    allow: list[dict[str, str]] = []
    """The "allow from now on" an approval offers: `scope` and `label` each."""
    arguments: list[str] = []
    """The arguments of its call, which an "allow from now on" pattern may keep."""
    tool: str | None = None
    """The tool of its call, as people read it, for "allow from now on"."""
    agent: str | None = None
    """The agent making its call; None for a direct call."""
