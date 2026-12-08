from aios.channels.web.web_channel import WebChannel
from aios.entities.conversations.channel_binding import ChannelBinding


class EmbedChannel(WebChannel):
    """Chat in a frame on another site's page (`Embed`). It works as the web chat
    does: the browser gets everything through `WebEventHub`, and the sender of a
    message is the user's web account, so who may chat is decided as there.

    A binding's `address` is the embed's name and its `thread` a fresh id, so a
    conversation shows which embedded chat it came from.
    """

    @property
    def name(self) -> str:
        return "embed"

    def binding_for(self, embed_id: str) -> ChannelBinding:
        return ChannelBinding(channel=self.name, address=embed_id, thread=self._ids.new_id())

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        return self.binding_for(address)
