from aios.agents.agent_unavailable_error import AgentUnavailableError


class NoRunnerError(AgentUnavailableError):
    """An agent runs on a runner, and none that fits is connected or has room."""
