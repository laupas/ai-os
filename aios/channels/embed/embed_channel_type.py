from aios.channels.channel_capability import ChannelCapability
from aios.channels.channel_type import ChannelType
from aios.channels.embed.embed_channel import EmbedChannel
from aios.channels.message_channel import MessageChannel
from aios.channels.setup_problem import SetupProblem
from aios.channels.setup_step import SetupStep


class EmbedChannelType(ChannelType):
    """The chat in a frame on other sites' pages. It needs no values: each embedded
    chat is configured in this channel's card (Settings → Channels), and people sign
    in with the console's own login, in a window of its own."""

    def __init__(self, channel: EmbedChannel) -> None:
        self._channel = channel

    @property
    def name(self) -> str:
        return "embed"

    @property
    def title(self) -> str:
        return "Embedded chat"

    @property
    def description(self) -> str:
        return (
            "The chat with one agent in a frame on another site's page, such as SharePoint "
            "or an intranet, with metadata from that page."
        )

    @property
    def capabilities(self) -> set[ChannelCapability]:
        return {ChannelCapability.CHAT}

    @property
    def setup(self) -> list[SetupStep]:
        return [
            SetupStep(
                text=(
                    "Use the console's own login (Settings → Login): the frame signs in "
                    "through it, in a window of its own."
                ),
            ),
            SetupStep(
                text=(
                    "Add an embedded chat below: its agent, who may use it, and the sites "
                    "that may show it."
                ),
            ),
            SetupStep(
                text=(
                    "Put the chat into the other site's page: as a frame, or as a script "
                    "that adds a chat button (the embedded chat's card copies both)."
                ),
                details=[
                    "SharePoint: allow this console's domain under Site settings → HTML "
                    "Field Security, then add an Embed web part with the frame.",
                    "Values for the agent go into the frame's address as ctx_<name>=…, "
                    "or are posted to the frame by a script of the page.",
                ],
            ),
        ]

    @property
    def problems(self) -> list[SetupProblem]:
        return [
            SetupProblem(
                symptom="The frame stays empty or the browser refuses to show it.",
                fix=(
                    "Add the page's origin (https://host, no path) to the embedded chat's "
                    "allowed sites."
                ),
            ),
            SetupProblem(
                symptom="The sign-in window does not open.",
                fix="Allow pop-ups for the page, or click Sign in again.",
            ),
        ]

    def create_channel(self, values: dict[str, str | None]) -> MessageChannel:
        return self._channel
