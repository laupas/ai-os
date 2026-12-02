from typing import Any

from claude_agent_sdk import AssistantMessage, Message, ResultMessage, ToolUseBlock

from aios.agents.agent_grant_rule import DELEGATE_TOOLS
from aios.entities.usage.token_counts import TokenCounts
from aios.entities.usage.turn_metrics import TurnMetrics


class UsageMeter:
    """Adds up what one turn uses from the SDK's message stream: tool calls, and the
    tokens of each agent (a subagent's messages carry the id of the call that
    started it). The result message has the totals and the cost."""

    def __init__(self, main_agent: str) -> None:
        self._main = main_agent
        self._delegations: dict[str, str] = {}
        self._seen: set[str] = set()
        self._tools: dict[str, int] = {}
        self._agents: dict[str, TokenCounts] = {}

    def observe(self, message: Message) -> None:
        if not isinstance(message, AssistantMessage):
            return
        for block in message.content:
            if isinstance(block, ToolUseBlock):
                self._tools[block.name] = self._tools.get(block.name, 0) + 1
                if block.name in DELEGATE_TOOLS:
                    agent = str(block.input.get("subagent_type") or "general-purpose")
                    self._delegations[block.id] = agent
        # One API response can arrive as several messages, each with its usage.
        key = message.message_id
        if message.usage is None or (key is not None and key in self._seen):
            return
        if key is not None:
            self._seen.add(key)
        agent = self._main
        if message.parent_tool_use_id is not None:
            agent = self._delegations.get(message.parent_tool_use_id, "unknown")
        before = self._agents.get(agent, TokenCounts())
        self._agents[agent] = before.plus(self._counts(message.usage))

    def metrics(self, result: ResultMessage) -> TurnMetrics:
        models: dict[str, float] = {}
        tokens = TokenCounts()
        for model, usage in (result.model_usage or {}).items():
            models[model] = float(usage.get("costUSD") or 0.0)
            tokens = tokens.plus(
                TokenCounts(
                    input=int(usage.get("inputTokens") or 0),
                    output=int(usage.get("outputTokens") or 0),
                    cache_read=int(usage.get("cacheReadInputTokens") or 0),
                    cache_write=int(usage.get("cacheCreationInputTokens") or 0),
                )
            )
        if not models:
            for counts in self._agents.values():
                tokens = tokens.plus(counts)
        return TurnMetrics(
            tokens=tokens,
            cost_usd=float(result.total_cost_usd or sum(models.values())),
            duration_ms=result.duration_ms,
            num_turns=result.num_turns,
            models=models,
            tools=dict(self._tools),
            agents=dict(self._agents),
        )

    @staticmethod
    def _counts(usage: dict[str, Any]) -> TokenCounts:
        return TokenCounts(
            input=int(usage.get("input_tokens") or 0),
            output=int(usage.get("output_tokens") or 0),
            cache_read=int(usage.get("cache_read_input_tokens") or 0),
            cache_write=int(usage.get("cache_creation_input_tokens") or 0),
        )
