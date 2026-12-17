from datetime import UTC, datetime
from pathlib import Path

from aios.conversations.artifact_store import ArtifactStore
from aios.entities.artifacts.artifact import Artifact
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.conversations.conversation import Conversation
from aios.entities.users.user import User
from aios.storages.readable_artifacts import ReadableArtifacts
from aios.tools.ai_content_mark import AiContentMark
from aios.tools.ai_image_mark import AiImageMark
from aios.tools.file_delete_tool import FileDeleteTool
from aios.tools.file_list_tool import FileListTool
from aios.tools.file_read_tool import FileReadTool
from aios.tools.file_write_tool import FileWriteTool
from aios.tools.storage_access_approval_rule import StorageAccessApprovalRule
from aios.tools.storage_write_content import StorageWriteContent
from aios.tools.tool_context import ToolContext
from aios.users.permission_audience import PermissionAudience
from tests.fakes.world import World
from tests.storages.storage_world import StorageWorld


class StorageToolWorld:
    """A `World` (Alice an administrator, Bob not) with storages, the file tools and
    their rule. Storages are made by each test."""

    def __init__(self, tmp_path: Path) -> None:
        self.world = World()
        w = self.world
        self.storages = StorageWorld(
            tmp_path / "data", w.store, w.conversations, PermissionAudience(w.authorizer), w.clock
        )
        self.artifacts = ArtifactStore(w.store)
        access = self.storages.access
        self.list = FileListTool(access, self.storages.files)
        self.read = FileReadTool(access, self.storages.reader)
        self.write = FileWriteTool(
            access,
            self.storages.files,
            ReadableArtifacts(self.artifacts, w.conversations),
            StorageWriteContent(AiContentMark(), AiImageMark()),
            self.storages.links,
        )
        self.delete = FileDeleteTool(access, self.storages.files)
        self.rule = StorageAccessApprovalRule(access)

    async def setup(self) -> "StorageToolWorld":
        await self.world.setup()
        return self

    async def conversation(
        self, cid: str, channel: str = "web", participants: list[str] | None = None
    ) -> str:
        now = self.world.clock.now()
        binding = ChannelBinding(channel=channel, address="x", thread=cid)
        await self.world.conversations.put(
            Conversation(
                id=cid,
                bindings=[binding],
                participants=participants or [],
                created_at=now,
                updated_at=now,
            )
        )
        return cid

    async def artifact(self, aid: str, cid: str, content: str = "# Report") -> Artifact:
        artifact = Artifact(
            id=aid,
            conversation_id=cid,
            user_id="alice",
            title="Weekly report",
            format=ArtifactFormat.MARKDOWN,
            content=content,
            created_at=datetime(2026, 12, 1, tzinfo=UTC),
        )
        await self.artifacts.put(artifact)
        return artifact

    @staticmethod
    def context(user: User, conversation_id: str = "c1") -> ToolContext:
        return ToolContext(
            conversation_id=conversation_id,
            user=user,
            binding=ChannelBinding(channel="web", address=user.id, thread="t"),
        )
