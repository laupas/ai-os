from collections.abc import Callable
from zoneinfo import ZoneInfo

from aios.agents.agent_catalog import AgentCatalog
from aios.common.clock import Clock
from aios.connectors.connector_catalog import ConnectorCatalog
from aios.connectors.sign_in_links import SignInLinks
from aios.engine.context_prompt_section import ContextPromptSection
from aios.engine.knowledge_prompt_section import KnowledgePromptSection
from aios.engine.memory_prompt_section import MemoryPromptSection
from aios.engine.opening_prompt_section import OpeningPromptSection
from aios.engine.storage_prompt_section import StoragePromptSection
from aios.engine.turn_request import TurnRequest
from aios.entities.users.language import Language
from aios.users.user_language import UserLanguage

FILES_LINE = (
    "- Images sent here and documents made here have references (aios:image/<id>, "
    "aios:artifact/<id>). To give one to a connector tool that takes a file, an "
    "image or a URL, pass the reference as that argument's whole value: ai-os puts "
    "the file in. Hand references on unchanged when you pass work to another agent."
)


class SystemPromptBuilder:
    """The main agent's prompt from the agent catalog (the orchestrator's, or that of
    the agent the conversation was started with), plus who is talking, where and when,
    the connectors this turn goes without because the user has not signed in to them,
    the language to write in (`UserLanguage`), where the conversation was started
    (`ContextPromptSection`), the message it began with if ai-os sent one on someone's
    behalf (`OpeningPromptSection`), the knowledge collections it may search
    (`KnowledgePromptSection`), and what `MemoryPromptSection` takes from the
    memories."""

    def __init__(
        self,
        agents: AgentCatalog,
        clock: Clock,
        timezone: Callable[[], str],
        memories: MemoryPromptSection,
        connectors: ConnectorCatalog | None = None,
        context: ContextPromptSection | None = None,
        links: SignInLinks | None = None,
        opening: OpeningPromptSection | None = None,
        languages: UserLanguage | None = None,
        knowledge: KnowledgePromptSection | None = None,
        storages: StoragePromptSection | None = None,
    ) -> None:
        self._storages = storages
        self._knowledge = knowledge
        self._languages = languages or UserLanguage(lambda: Language.EN)
        self._opening = opening or OpeningPromptSection()
        self._links = links or SignInLinks(None)
        self._context = context or ContextPromptSection()
        self._connectors = connectors
        self._agents = agents
        self._clock = clock
        self._timezone = timezone
        self._memories = memories

    def build(self, request: TurnRequest) -> str:
        zone = ZoneInfo(self._timezone())
        now = self._clock.now().astimezone(zone)
        main = self._agents.main(request.conversation.agent)
        lines = [
            self._agents.prompt_of(main, request.user),
            "",
            "# This turn",
            f"- You are talking with {request.user.name} (user id {request.user.id}).",
            f"- Channel: {request.binding.channel}, address {request.binding.address}.",
            f"- Local time: {now.strftime('%A %Y-%m-%d %H:%M')} ({zone.key}).",
            self._language_line(request),
            FILES_LINE,
        ]
        if request.voice:
            lines.append(
                f"- {request.user.name} is speaking, not typing: their message is a "
                "transcript and may contain misheard words. Your reply will be read aloud, "
                "so write it for listening: short, plain sentences, no tables, lists, "
                "headings, links or code. Offer to send details in writing instead."
            )
        unavailable = self._connectors.unavailable_for(request.user) if self._connectors else []
        if unavailable:
            lines += self._sign_in(request, unavailable)
        lines += self._context.lines(request.conversation)
        lines += self._opening.lines(request.conversation)
        if self._knowledge is not None:
            lines += self._knowledge.lines(main.id, request.user, request.conversation)
        if self._storages is not None:
            lines += self._storages.lines(main.id, request.user, request.conversation)
        # An anonymous visitor is one of many as the same guest user: what the others
        # told it is not theirs to read.
        context = request.conversation.context
        if context is None or context.visitor is None:
            lines += self._memories.lines(request.user, request.text)
        return "\n".join(lines) + "\n"

    def _language_line(self, request: TurnRequest) -> str:
        language = self._languages.of(request.user).english_name
        return (
            f"- {request.user.name}'s language is {language}: write to them in {language}, "
            "including on a trigger's run and in what you ask them. If they write to you in "
            "another language, answer in that one."
        )

    def _sign_in(self, request: TurnRequest, unavailable: list[str]) -> list[str]:
        """The connectors this turn goes without, and how the user signs in to them:
        a link per connector, after which the conversation goes on by itself."""
        name = request.user.name
        links = {c: self._links.of(c, request.conversation.id) for c in unavailable}
        if not all(links.values()):
            return [
                f"- Not available in this turn, because {name} has not signed in with their "
                f"own account (or the sign-in expired): {', '.join(unavailable)}. If a request "
                "needs one, say so and ask them to sign in under Connectors in the ai-os web "
                "console; do not try another way."
            ]
        return [
            f"- Not available in this turn, because {name} has not signed in with their own "
            f"account (or the sign-in expired): {', '.join(unavailable)}. If a request needs "
            "one, do not try another way: say so in a sentence and give them its sign-in "
            "link as a link, then stop. Once they have signed in, this conversation goes "
            "on by itself with the connector, and you continue with the request.",
            *(f"  - {c}: {link}" for c, link in links.items()),
        ]
