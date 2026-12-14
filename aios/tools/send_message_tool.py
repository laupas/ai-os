from typing import Any

from aios.conversations.conversation_opener import ConversationOpener
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.message_role import MessageRole
from aios.entities.conversations.opening_message import OpeningMessage
from aios.entities.users.language import Language
from aios.entities.users.user import User
from aios.messaging.sender_directory import SenderDirectory
from aios.storage.collection import Collection
from aios.tools.aios_tool import AiosTool
from aios.tools.message_footer import MessageFooter
from aios.tools.message_recipients import MessageRecipients
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.users.user_language import UserLanguage

MAX_LISTED_LANGUAGES = 50
"""A description is sent with every turn: past this many people, the rest are left out."""


class SendMessageTool(AiosTool):
    """Sends a message to a known user, or to each member of a team. Whether that
    needs approval is decided by `SendMessageApprovalRule` before this runs.

    On a chat channel (Teams) the message opens a conversation of the recipient's
    own, so their reply has it as context (`ConversationOpener`). Every message
    carries the AI notice (`MessageFooter`), so its recipient knows an AI wrote it.
    Its description names each recipient's language, so the agent writes in it."""

    NAME = "send_message"

    def __init__(
        self,
        recipients: MessageRecipients,
        senders: SenderDirectory,
        recorder: MessageRecorder,
        opener: ConversationOpener,
        footer: MessageFooter,
        users: Collection[User] | None = None,
        languages: UserLanguage | None = None,
    ) -> None:
        self._users = users
        self._languages = languages
        self._recipients = recipients
        self._senders = senders
        self._recorder = recorder
        self._opener = opener
        self._footer = footer

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Send a message to a known user, by name or alias, or to every member of a "
            "team (`team:<id>` or the team's name), via one of: "
            f"{', '.join(self._senders.names()) or 'none enabled'}. "
            "Each team member gets it on their own account there. Messages to people who "
            "are not trusted need the owner's approval, which is asked automatically."
        )

    def description_for(self, context: ToolContext) -> str:
        return f"{self.description} {self._language_hint()}".rstrip()

    def _language_hint(self) -> str:
        """Which language to write `text` in: the installation's, except for the people
        who chose another. A team with several languages gets the installation's."""
        if self._languages is None:
            return ""
        default = self._languages.default()
        own = sorted(
            (u for u in (self._users.all() if self._users else []) if self._speaks_other(u)),
            key=lambda u: u.name.casefold(),
        )
        hint = f"Write the text in the recipient's language: {default.english_name}" + (
            ", except for " if own else "."
        )
        if own:
            listed = [
                f"{u.name} ({self._languages.of(u).english_name})"
                for u in own[:MAX_LISTED_LANGUAGES]
            ]
            hint += ", ".join(listed) + "."
        return hint + f" A team whose members speak different languages: {default.english_name}."

    def _language_of(self, user: User) -> Language:
        return self._languages.of(user) if self._languages else Language.EN

    def _speaks_other(self, user: User) -> bool:
        assert self._languages is not None
        return user.language is not None and user.language != self._languages.default()

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "recipient": {"type": "string", "description": "User name or alias, or team"},
                "via": {"type": "string", "enum": self._senders.names() or ["none"]},
                "text": {"type": "string"},
                "subject": {
                    "type": "string",
                    "description": "Mail: the subject; elsewhere a line above the text",
                },
            },
            "required": ["recipient", "via", "text"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        recipient, via = str(args["recipient"]), str(args["via"])
        found = self._recipients.find(recipient)
        if found is None:
            raise ToolError(f"No user or team called {recipient!r}.")
        reachable = [u for u in found.users if u.account_for(via) is not None]
        if not reachable:
            if found.team:
                raise ToolError(f"Nobody in {found.label} has a {via} account.")
            raise ToolError(f"{found.label} has no {via} account.")
        sender = self._senders.get(via)
        if sender is None:
            raise ToolError(f"Sending via {via} is not enabled.")
        written = str(args["text"])
        sent: list[str] = []
        failed: list[str] = []
        for user in reachable:
            account = user.account_for(via)
            assert account is not None
            text = self._footer.add(written, context.user.name, self._language_of(user))
            result = await sender.send(account, text, args.get("subject"))
            outcome = "sent" if result.ok else f"FAILED ({result.detail})"
            if result.ok:
                sent.append(user.name)
                if result.binding is not None:
                    opening = OpeningMessage(
                        text=text,
                        sender_id=context.user.id,
                        sender_name=context.user.name,
                        via=via,
                    )
                    await self._opener.open(result.binding, user, opening)
            else:
                failed.append(f"{user.name} ({result.detail})" if found.team else result.detail)
            await self._recorder.record(
                context.conversation_id,
                MessageRole.TOOL,
                f"{via} message to {user.name} ({account.address}) {outcome}:\n{text}",
                context.binding.channel,
                context.user.id,
            )
        if not found.team:
            if failed:
                raise ToolError(f"Sending failed: {failed[0]}")
            return f"Sent to {found.label} via {via}."
        missed = [u.name for u in found.users if u not in reachable]
        if not sent:
            raise ToolError(f"Sending to {found.label} failed: {', '.join(failed)}")
        parts = [f"Sent to {found.label} via {via}: {', '.join(sent)}."]
        if failed:
            parts.append(f"Failed: {', '.join(failed)}.")
        if missed:
            parts.append(f"No {via} account: {', '.join(missed)}.")
        return " ".join(parts)
