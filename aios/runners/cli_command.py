from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

PLACEHOLDER = "claude"


class CliCommand:
    """The Claude CLI's arguments for the options, as the SDK would start it here.
    A runner puts its own CLI in front; the command line is the SDK's own, so it
    stays right as the SDK changes. (It is the SDK's internal builder: check it
    after every SDK update.)"""

    @staticmethod
    def args(options: ClaudeAgentOptions) -> list[str]:
        transport = SubprocessCLITransport(prompt="", options=options)
        transport._cli_path = PLACEHOLDER
        return transport._build_command()[1:]
