import base64

import pytest
from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny, ToolPermissionContext

from aios.agents.agent_tracker import AgentTracker
from aios.approvals.rule_based_approval_policy import RuleBasedApprovalPolicy
from aios.conversations.artifact_store import ArtifactStore
from aios.conversations.conversation_file_error import ConversationFileError
from aios.conversations.conversation_files import ConversationFiles
from aios.conversations.image_store import ImageStore
from aios.engine.tool_permission_gate import ToolPermissionGate
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.stored_image import StoredImage
from aios.entities.users.user import User
from aios.tools.tool_context import ToolContext
from aios.tools.tool_permits import ToolPermits
from tests.fakes.world import World

PNG = base64.b64encode(b"\x89PNG fake").decode()
IMAGE_ID, OTHER_ID, ARTIFACT_ID = "a" * 16, "b" * 16, "c" * 16


async def _files() -> ConversationFiles:
    world = await World().setup()
    images = ImageStore(world.store, None, world.ids)  # type: ignore[arg-type]
    artifacts = ArtifactStore(world.store)
    for image_id, conversation in ((IMAGE_ID, "c1"), (OTHER_ID, "c2")):
        image = StoredImage(
            id=image_id,
            conversation_id=conversation,
            mime_type="image/png",
            width=1,
            height=1,
            data=PNG,
        )
        await world.store.put("images", image.id, image.model_dump(mode="json"))
    await artifacts.put(
        Artifact(
            id=ARTIFACT_ID,
            conversation_id="c1",
            user_id="u",
            title="Report",
            format=ArtifactFormat.HTML,
            content="<h1>Grüezi</h1>",
            created_at=world.clock.now(),
        )
    )
    return ConversationFiles(artifacts, images)


async def test_a_reference_becomes_the_file_wherever_it_is_a_whole_value() -> None:
    files = await _files()
    filled = await files.fill(
        "c1",
        {
            "text": f"see aios:image/{IMAGE_ID}",
            "image": f"aios:image/{IMAGE_ID}",
            "more": [{"file": f" aios:artifact/{ARTIFACT_ID} "}, 3],
        },
    )
    assert filled["text"] == f"see aios:image/{IMAGE_ID}"  # inside text it stays text
    assert filled["image"] == f"data:image/png;base64,{PNG}"
    url = filled["more"][0]["file"]
    assert url.startswith("data:text/html;charset=utf-8;base64,")
    assert base64.b64decode(url.split(",", 1)[1]).decode() == "<h1>Grüezi</h1>"
    assert filled["more"][1] == 3


async def test_a_call_without_a_reference_is_left_as_it_is() -> None:
    files = await _files()
    given = {"text": "hello", "n": 1}
    assert await files.fill("c1", given) is given


@pytest.mark.parametrize("ref", [f"aios:image/{OTHER_ID}", f"aios:artifact/{'d' * 16}"])
async def test_a_file_of_another_conversation_or_none_is_refused(ref: str) -> None:
    files = await _files()
    with pytest.raises(ConversationFileError):
        await files.fill("c1", {"image": ref})


def _check(files: ConversationFiles, permits: ToolPermits):
    gate = ToolPermissionGate(RuleBasedApprovalPolicy([]), approvals=None, files=files)  # type: ignore[arg-type]
    context = ToolContext(
        conversation_id="c1",
        user=User(id="u", name="U"),
        binding=ChannelBinding(channel="web", address="a", thread="t"),
    )
    return gate.for_context(context, AgentTracker(), permits)


async def test_the_gate_puts_the_file_into_a_connector_call_and_its_permit() -> None:
    files, permits = await _files(), ToolPermits()
    permits.expect("mcp__linkedin__")  # as the relay does
    check = _check(files, permits)
    result = await check(
        "mcp__linkedin__create_post",
        {"text": "hi", "image": f"aios:image/{IMAGE_ID}"},
        ToolPermissionContext(),
    )
    assert isinstance(result, PermissionResultAllow)
    sent = {"text": "hi", "image": f"data:image/png;base64,{PNG}"}
    assert result.updated_input == sent
    assert permits.take("mcp__linkedin__create_post", sent)


async def test_the_gate_leaves_ai_os_tools_alone_and_refuses_a_foreign_file() -> None:
    files = await _files()
    check = _check(files, ToolPermits())
    own = {"text": f"aios:image/{IMAGE_ID}"}
    result = await check("mcp__aios__note", own, ToolPermissionContext())
    assert isinstance(result, PermissionResultAllow) and result.updated_input == own
    foreign = await check(
        "mcp__linkedin__create_post", {"image": f"aios:image/{OTHER_ID}"}, ToolPermissionContext()
    )
    assert isinstance(foreign, PermissionResultDeny) and "not a file" in foreign.message
