from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.message import Message
from aios.entities.conversations.message_role import MessageRole

LABELS = {
    MessageRole.USER: "User",
    MessageRole.ASSISTANT: "You",
    MessageRole.ACTIVITY: "Your steps",
    MessageRole.TOOL: "ai-os",
    MessageRole.ARTIFACT: "Document",
}


class ConversationHistory:
    """The conversation so far as ai-os recorded it, for a turn that cannot resume
    its agent's session (its transcript is gone or on a computer out of reach):
    the newest messages that fit `max_chars`, oldest first. Only what was said and
    done, not the tools' results; it does not depend on any one agent program.
    """

    HEADER = (
        "[Earlier in this conversation; your own record of it could not be continued, "
        "so this is what was said. Tool results are not in it: fetch again what you need.]"
    )
    FOOTER = "[The new message follows.]"

    def __init__(self, recorder: MessageRecorder, max_chars: int = 40_000) -> None:
        self._recorder = recorder
        self._max = max_chars

    async def before(self, conversation_id: str, current: str) -> str | None:
        """The block to put before the new message `current`; None when there is
        nothing before it."""
        messages = await self._recorder.history(conversation_id)
        if messages and messages[-1].role is MessageRole.USER and messages[-1].text == current:
            messages = messages[:-1]  # the message this turn answers
        lines: list[str] = []
        used = 0
        for message in reversed(messages):
            line = self._line(message)
            if line is None:
                continue
            if used + len(line) > self._max:
                break
            lines.append(line)
            used += len(line)
        if not lines:
            return None
        return "\n\n".join([self.HEADER, *reversed(lines), self.FOOTER])

    @staticmethod
    def _line(message: Message) -> str | None:
        label = LABELS.get(message.role)
        text = message.text.strip()
        if label is None or not text:
            return None
        when = message.created_at.strftime("%Y-%m-%d %H:%M")
        refs = [ConversationFiles.image_ref(i.id) for i in message.images]
        if message.artifact is not None:
            refs.append(ConversationFiles.artifact_ref(message.artifact.id))
        files = f" ({', '.join(refs)})" if refs else ""
        return f"{label}, {when}{files}: {text}"
