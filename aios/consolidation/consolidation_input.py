from datetime import datetime

from aios.common.secret_scanner import SecretScanner
from aios.config.memory_consolidation_config import MemoryConsolidationConfig
from aios.consolidation.consolidation_mark import MARK
from aios.consolidation.consolidation_material import ConsolidationMaterial
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.conversation import Conversation
from aios.entities.conversations.message import Message
from aios.entities.conversations.message_role import MessageRole
from aios.entities.memories.memory import Memory
from aios.entities.users.user import User
from aios.storage.collection import Collection

READ = (MessageRole.USER, MessageRole.ASSISTANT)
"""What a pass reads of a conversation: what people and ai-os said, not the steps
of a turn, the documents, or what was done on someone's behalf."""


class ConsolidationInput:
    """Collects what one user's pass reads, and nothing their own turns could not:

    - conversations they may read (their own and those shared with their teams),
      never a hidden one, an embedded chat's visitor's, or a pass's own;
    - only messages after the last pass, oldest first, so what does not fit under
      `max_input_chars` is read next time rather than skipped;
    - every memory their turns see (theirs, their teams', everyone's), with ids, so
      the plan can name them; at most half the budget.

    Every credential in it is replaced by `[redacted]` before the model sees it."""

    def __init__(
        self,
        conversations: Collection[Conversation],
        recorder: MessageRecorder,
        memories: Collection[Memory],
        users: Collection[User],
        scanner: SecretScanner,
    ) -> None:
        self._conversations = conversations
        self._recorder = recorder
        self._memories = memories
        self._users = users
        self._scanner = scanner

    async def collect(
        self, user: User, since: datetime, config: MemoryConsolidationConfig
    ) -> ConsolidationMaterial:
        visible = {m.id: m for m in self._memories.filter(lambda m: m.visible_to(user))}
        memories_text = self._memories_text(list(visible.values()), config.max_input_chars // 2)
        budget = config.max_input_chars - len(memories_text)
        pending = await self._new_messages(user, since)
        if not pending:
            return ConsolidationMaterial(memories=visible)
        taken: list[tuple[Conversation, Message, str]] = []
        used = 0
        for conversation, message in pending:
            line = self._line(message, config.max_message_chars)
            if used + len(line) > budget and taken:
                break
            taken.append((conversation, message, line))
            used += len(line)
        return ConsolidationMaterial(
            memories=visible,
            memories_text=memories_text,
            conversations_text=self._conversations_text(taken),
            conversations=len({c.id for c, _, _ in taken}),
            messages=len(taken),
            truncated=len(taken) < len(pending),
            read_until=taken[-1][1].created_at,
        )

    def readable(self, user: User, since: datetime) -> list[Conversation]:
        """The conversations a pass for `user` may read that changed after `since`."""
        return self._conversations.filter(
            lambda c: (
                c.readable_by(user)
                and not c.hidden
                and c.trigger_id != MARK
                and (c.context is None or c.context.visitor is None)
                and c.updated_at > since
            )
        )

    async def _new_messages(
        self, user: User, since: datetime
    ) -> list[tuple[Conversation, Message]]:
        found = []
        for conversation in self.readable(user, since):
            for message in await self._recorder.history(conversation.id):
                if message.role in READ and message.created_at > since and message.text.strip():
                    found.append((conversation, message))
        found.sort(key=lambda pair: pair[1].created_at)
        return found

    def _line(self, message: Message, limit: int) -> str:
        text = self._scanner.redact(message.text.strip())
        if len(text) > limit:
            text = text[:limit] + " [cut off]"
        if message.role is MessageRole.ASSISTANT:
            who = "ai-os"
        else:
            author = self._users.get(message.author_user_id or "")
            who = author.name if author is not None else "someone"
        return f"[{message.created_at:%Y-%m-%d %H:%M}] {who}: {text}\n"

    def _conversations_text(self, taken: list[tuple[Conversation, Message, str]]) -> str:
        blocks: dict[str, list[str]] = {}
        titles: dict[str, str] = {}
        for conversation, _, line in taken:
            blocks.setdefault(conversation.id, []).append(line)
            titles[conversation.id] = conversation.title or "Untitled"
        return "\n".join(
            f"## {self._scanner.redact(titles[cid])}\n{''.join(lines)}"
            for cid, lines in blocks.items()
        )

    def _memories_text(self, memories: list[Memory], limit: int) -> str:
        lines = []
        used = 0
        for memory in sorted(memories, key=lambda m: (m.kind, (m.subject or "").casefold())):
            if memory.user_id is not None:
                scope = "own"
            elif memory.team_id is not None:
                scope = f"team:{memory.team_id}"
            else:
                scope = "everyone"
            subject = memory.subject or "-"
            text = self._scanner.redact(memory.text).replace("\n", " ")
            line = f"- id={memory.id} | {memory.kind.value} | {scope} | {subject} | {text}\n"
            if used + len(line) > limit:
                lines.append("- … (more memories not shown)\n")
                break
            lines.append(line)
            used += len(line)
        return "".join(lines)
