import base64

import pytest

from aios.channels.channel_directory import ChannelDirectory
from aios.channels.web.web_channel import WebChannel
from aios.conversations.artifact_publisher import ArtifactPublisher
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.image_normalizer import ImageNormalizer
from aios.conversations.image_store import ImageStore
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.imaging.image_settings import ImageSettings
from aios.tools.ai_image_mark import SOURCE_TYPE, AiImageMark
from aios.tools.create_image_tool import CreateImageTool
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from tests.fakes.fake_image_generator import FakeImageGenerator, tiny_png
from tests.fakes.world import World

FAKE = ChannelBinding(channel="fake", address="room", thread="t")
WEB = ChannelBinding(channel="web", address="alice@example.com", thread="w")


class Setup:
    async def start(self, generator: FakeImageGenerator) -> "Setup":
        self.world = world = await World().setup()
        world.channels = ChannelDirectory(
            {"fake": lambda: world.channel, "web": lambda: WebChannel(world.ids)}, ["fake", "web"]
        )
        conversation = await world.resolver.resolve(FAKE, world.alice)
        await world.resolver.attach(conversation, WEB)
        self.cid = conversation.id
        self.artifacts = ArtifactStore(world.store)
        self.images = ImageStore(world.store, ImageNormalizer(), world.ids)
        publisher = ArtifactPublisher(
            self.artifacts,
            world.recorder,
            world.conversations,
            world.channels,
            world.clock,
            world.ids,
            "https://aios.example/",
        )
        self.generator = generator
        self.tool = CreateImageTool(
            generator,
            ImageSettings(None),
            ConversationFiles(self.artifacts, self.images),
            publisher,
            AiImageMark(),
        )
        self.context = ToolContext(conversation_id=self.cid, user=world.alice, binding=FAKE)
        return self


async def test_a_picture_is_drawn_marked_and_shown_like_an_artifact() -> None:
    s = await Setup().start(FakeImageGenerator())
    result = await s.tool.run(
        {"prompt": "a fox in the snow", "shape": "landscape", "quality": "high"}, s.context
    )
    [request] = s.generator.requests
    assert request.prompt == "a fox in the snow" and request.shape.size == "1536x1024"
    assert request.quality == "high"
    [message] = await s.world.recorder.history(s.cid)
    assert message.artifact is not None and message.artifact.format is ArtifactFormat.PNG
    assert message.text == "a fox in the snow"
    assert f"aios:artifact/{message.artifact.id}" in result
    kept = await s.artifacts.get(message.artifact.id)
    assert kept is not None and SOURCE_TYPE.encode() in kept.data
    assert kept.file_name == "a-fox-in-the-snow.png"
    # Where no file can go, the picture is linked.
    [text] = s.world.channel.texts()
    assert "🖼️" in text and "https://aios.example/#/chat/" in text


async def test_the_default_quality_is_the_configured_one() -> None:
    s = await Setup().start(FakeImageGenerator())
    await s.tool.run({"prompt": "x", "title": "X"}, s.context)
    assert s.generator.requests[0].quality == "medium"
    assert s.generator.requests[0].shape == "square"


async def test_a_picture_of_the_conversation_can_be_changed() -> None:
    s = await Setup().start(FakeImageGenerator())
    sent = await s.images.add(s.cid, tiny_png("blue"))
    await s.tool.run({"prompt": "make it red", "source": f"aios:image/{sent.id}"}, s.context)
    request = s.generator.requests[0]
    assert request.source is not None and request.source_type == sent.mime_type
    # ... and so can a picture made here.
    [message] = await s.world.recorder.history(s.cid)
    assert message.artifact is not None
    await s.tool.run(
        {"prompt": "now green", "source": f"aios:artifact/{message.artifact.id}"}, s.context
    )
    assert s.generator.requests[1].source_type == "image/png"


async def test_another_conversations_picture_or_a_document_is_refused() -> None:
    s = await Setup().start(FakeImageGenerator())
    elsewhere = await s.images.add("other", tiny_png())
    with pytest.raises(ToolError, match="not a file of this conversation"):
        await s.tool.run({"prompt": "x", "source": f"aios:image/{elsewhere.id}"}, s.context)
    with pytest.raises(ToolError, match="no reference"):
        await s.tool.run({"prompt": "x", "source": "https://example.com/a.png"}, s.context)
    assert s.generator.requests == []


async def test_not_set_up_or_failing_says_so() -> None:
    s = await Setup().start(FakeImageGenerator(available=False))
    with pytest.raises(ToolError, match="Settings → Images"):
        await s.tool.run({"prompt": "x"}, s.context)
    s = await Setup().start(FakeImageGenerator(error="the image service said 400: unsafe"))
    with pytest.raises(ToolError, match="400: unsafe"):
        await s.tool.run({"prompt": "x"}, s.context)
    assert await s.world.recorder.history(s.cid) == []


@pytest.mark.parametrize(
    "args",
    [
        {"prompt": "  "},
        {"prompt": "x" * 8001},
        {"prompt": "x", "title": "t" * 201},
        {"prompt": "x", "shape": "round"},
        {"prompt": "x", "quality": "ultra"},
    ],
)
async def test_bad_input_is_refused(args: dict[str, str]) -> None:
    s = await Setup().start(FakeImageGenerator())
    with pytest.raises(ToolError):
        await s.tool.run(args, s.context)


async def test_a_picture_reaches_a_connector_as_a_png_data_url() -> None:
    s = await Setup().start(FakeImageGenerator())
    await s.tool.run({"prompt": "x"}, s.context)
    [message] = await s.world.recorder.history(s.cid)
    assert message.artifact is not None
    files = ConversationFiles(s.artifacts, s.images)
    filled = await files.fill(s.cid, {"image_url": f"aios:artifact/{message.artifact.id}"})
    prefix = "data:image/png;base64,"
    assert filled["image_url"].startswith(prefix)
    assert base64.b64decode(filled["image_url"][len(prefix) :]).startswith(b"\x89PNG")
