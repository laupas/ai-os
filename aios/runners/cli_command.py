import dataclasses

from claude_agent_sdk import ClaudeAgentOptions
from claude_agent_sdk._internal.transport.subprocess_cli import SubprocessCLITransport

PLACEHOLDER = "claude"


class CliCommand:
    """The Claude CLI's arguments for the options, as the SDK would start it here.
    A runner puts its own CLI in front; the command line is the SDK's own, so it
    stays right as the SDK changes. (It is the SDK's internal builder: check it
    after every SDK update.)

    The SDK applies its `can_use_tool` setup (permission prompts over stdio) only
    to the transport it makes itself, never to one handed to it. Without it the
    CLI on the runner never asks ai-os and refuses every tool that needs a yes, so
    it is applied here the same way."""

    @staticmethod
    def args(options: ClaudeAgentOptions) -> list[str]:
        if options.can_use_tool is not None and not options.permission_prompt_tool_name:
            options = dataclasses.replace(options, permission_prompt_tool_name="stdio")
        transport = SubprocessCLITransport(prompt="", options=options)
        transport._cli_path = PLACEHOLDER
        return transport._build_command()[1:]
