from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class AgentConfig(BaseModel):
    model_config = ConfigDict(use_attribute_docstrings=True)

    model: str | None = None
    """None uses the Claude Code default."""

    auth: Literal["subscription", "api_key"] = "subscription"
    """How ai-os signs in to Claude: `subscription` with a Claude Code token
    (`claude setup-token`, the variable CLAUDE_CODE_OAUTH_TOKEN), `api_key` with an
    Anthropic API key (the variable ANTHROPIC_API_KEY). Both are set in the console
    under Settings, Claude; the process environment is the fallback."""

    builtin_tools: list[str] = [
        "Task",
        "Skill",
        "WebSearch",
        "WebFetch",
        "TodoWrite",
        "Read",
        "Grep",
        "Glob",
        "Edit",
        "Write",
    ]
    """Built-in Claude Code tools agents may use. Never Bash. The file tools only reach
    the folders under `files` in aios.yaml, and nothing when none are set. This is
    the most any agent may get: each agent's own built-in tools are a subset."""

    manager_builtin_tools: list[str] = ["WebSearch", "WebFetch", "Read"]
    """The built-in tools somebody with `manage_agents` but not `administer` may
    grant an agent; every other one only an administrator grants. Read reaches only
    the folders under `files.read_roots`, so take it out here once those hold what
    not every agent manager should hand on. Applies at once."""

    turn_timeout_seconds: int = 600
    """A turn still running after this long is stopped. Time spent waiting for an
    approval does not count."""

    max_parallel_turns: int = Field(3, ge=1)
    """Turns that run here at once; each starts a Claude CLI, which takes memory and
    CPU. More wait for a slot: chats first, then workflow steps, then triggers. A
    turn waiting for an approval or a workflow lends its slot meanwhile. Turns on a
    runner do not count (the runner's own `max_parallel` does). Applies at once."""

    max_queued_turns: int = Field(50, ge=0)
    """Turns that may wait for a slot; beyond that a new turn is refused, and a
    webhook answers 503. Applies at once."""

    overflow_after_seconds: float = Field(10, ge=0)
    """How long a turn waits for its place (a slot here, or the runner its last
    turn ran on) before it goes to another: a runner that takes overflow, or a
    free slot here. Applies at once."""

    runner_wait_seconds: int = Field(300, ge=0)
    """How long a turn for an agent on a runner waits while every fitting runner is
    busy before it gives up. A runner that is not connected is not waited for."""

    @field_validator("builtin_tools")
    @classmethod
    def _never_bash(cls, tools: list[str]) -> list[str]:
        # The process environment holds every secret; a shell would read them all.
        if "Bash" in tools:
            raise ValueError("Bash is never given to agents: the environment holds the secrets")
        return tools
