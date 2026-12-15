import asyncio
import json
import logging
from typing import Any

from aios.channels.mail.parsed_mail import ParsedMail
from aios.channels.mail.quote_splitter import QuoteSplitter
from aios.conversations.conversation_delivery import ConversationDelivery
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.conversation_resolver import ConversationResolver
from aios.conversations.document_keeper import DocumentKeeper
from aios.conversations.inbound_file import InboundFile
from aios.conversations.message_recorder import MessageRecorder
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.message_role import MessageRole
from aios.entities.mail.mail_route import MailRoute
from aios.entities.users.user import User
from aios.entities.workflows.run_status import RunStatus
from aios.workflows.workflow_start_error import WorkflowStartError
from aios.workflows.workflow_starter import WorkflowStarter

log = logging.getLogger(__name__)


class MailWorkflowStarter:
    """Starts a mail route's workflow with the mail as inputs: the route's own
    `inputs`, plus `from`, `subject`, `date`, `text` (what the sender wrote now),
    `quoted` (the rest), `attachments` (name, type and, for a PDF, its
    `aios:artifact/<id>`, which an agent step reads through `documents`) and
    `conversation_id`.

    The mail is recorded in a conversation first, so its PDFs have a home and the
    console shows what arrived: the mail thread's own for a known sender, whose
    answer (the run's output) then goes back by mail; a console conversation of the
    run's user for a stranger, who is never answered."""

    def __init__(
        self,
        workflows: WorkflowStarter,
        resolver: ConversationResolver,
        recorder: MessageRecorder,
        documents: DocumentKeeper,
        delivery: ConversationDelivery,
    ) -> None:
        self._workflows = workflows
        self._resolver = resolver
        self._recorder = recorder
        self._documents = documents
        self._delivery = delivery
        self._tasks: set[asyncio.Task[None]] = set()

    async def start(
        self,
        route: MailRoute,
        mail: ParsedMail,
        user: User,
        binding: ChannelBinding,
        shown: str,
        files: list[InboundFile],
        answer: bool,
    ) -> None:
        """`shown`: the mail as recorded in the conversation; `answer`: whether the
        run's output goes back (only ever to a known sender)."""
        assert route.workflow is not None
        conversation = await self._resolver.resolve(binding, user)
        if conversation.title is None:
            await self._resolver.update(conversation.id, title=f"✉️ {mail.subject or route.id}")
        await self._recorder.record(
            conversation.id, MessageRole.USER, shown, binding.channel, user.id if answer else None
        )
        kept, refused = await self._documents.keep(conversation.id, user.id, binding.channel, files)
        refs = dict(
            zip(
                [f.name for f in files if f.name not in refused],
                [ConversationFiles.artifact_ref(k.id) for k in kept],
                strict=False,
            )
        )
        split = QuoteSplitter.split(mail.text)
        inputs: dict[str, Any] = {
            **route.inputs,
            "from": mail.sender,
            "subject": mail.subject,
            "date": mail.date.isoformat() if mail.date else None,
            "text": split.own if answer else "",
            "quoted": split.rest if answer else mail.text,
            "attachments": [
                {"name": a.name, "mime_type": a.mime_type}
                | ({"ref": refs[a.name]} if a.name in refs else {})
                for a in mail.attachments
            ],
            "conversation_id": conversation.id,
        }
        try:
            run = await self._workflows.start(route.workflow, user, inputs, "mail")
        except WorkflowStartError as exc:
            log.warning("mail route %s: workflow not started: %s", route.id, exc)
            if answer:
                await self._say(
                    conversation.id, f"The workflow {route.workflow} did not start: {exc}"
                )
            return
        log.info("mail route %s started workflow run %s", route.id, run.id)
        if answer and route.reply:
            task = asyncio.create_task(self._answer_when_done(conversation.id, run.id))
            self._tasks.add(task)
            task.add_done_callback(self._tasks.discard)

    async def _answer_when_done(self, conversation_id: str, run_id: str) -> None:
        try:
            run = await self._workflows.wait(run_id)
        except Exception:
            log.exception("workflow run %s could not be waited for", run_id)
            return
        if run.status is RunStatus.DONE:
            output = run.output
            text = (
                output
                if isinstance(output, str)
                else json.dumps(output, ensure_ascii=False, indent=2)
            )
            await self._say(conversation_id, text or "Done.")
        elif run.status is RunStatus.FAILED:
            await self._say(conversation_id, f"The workflow failed: {run.error or 'unknown error'}")

    async def _say(self, conversation_id: str, text: str) -> None:
        conversation = self._resolver.get(conversation_id)
        if conversation is None:
            return
        await self._delivery.send(conversation, text)
        await self._recorder.record(conversation_id, MessageRole.ASSISTANT, text, "mail")
