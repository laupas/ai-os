import asyncio
from pathlib import Path

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ResultMessage,
    TextBlock,
    query,
)

from aios.engine.claude_credentials import ClaudeCredentials
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.knowledge.rerank_outcome import RerankOutcome
from aios.knowledge.rerank_prompt import RerankPrompt
from aios.knowledge.rerank_reply import RerankReply
from aios.knowledge.reranker import Reranker

TIMEOUT_SECONDS = 30


class ClaudeReranker(Reranker):
    """Asks a Claude model (Haiku unless another is set) to order the passages,
    through the same CLI and sign-in a turn uses, with nothing else: no tools, no
    connectors, no project settings, one turn. The passages go to Anthropic as
    every turn's text does; the cost is added to the turn that searched."""

    def __init__(
        self, settings: KnowledgeSettings, credentials: ClaudeCredentials, repo_dir: Path
    ) -> None:
        self._settings = settings
        self._credentials = credentials
        self._repo_dir = Path(repo_dir)

    def is_on(self) -> bool:
        return self._settings.rerank() and bool(
            self._credentials.env().get(self._credentials.variable)
        )

    async def rerank(self, query_text: str, passages: list[str]) -> RerankOutcome:
        options = ClaudeAgentOptions(
            cwd=str(self._repo_dir),
            setting_sources=[],
            tools=[],
            allowed_tools=[],
            mcp_servers={},
            strict_mcp_config=True,
            max_turns=1,
            model=self._settings.rerank_model(),
            env=self._credentials.env(),
        )
        reply: list[str] = []
        usd = 0.0
        error: str | None = None
        async with asyncio.timeout(TIMEOUT_SECONDS):
            async for message in query(
                prompt=RerankPrompt.of(query_text, passages), options=options
            ):
                if isinstance(message, AssistantMessage):
                    reply += [b.text for b in message.content if isinstance(b, TextBlock)]
                    error = error or message.error
                elif isinstance(message, ResultMessage):
                    usd = message.total_cost_usd or 0.0
                    if message.is_error:
                        error = error or message.result or "the model answered with an error"
        if error:
            raise RuntimeError(error)
        return RerankOutcome(order=RerankReply.order(" ".join(reply), len(passages)), usd=usd)
