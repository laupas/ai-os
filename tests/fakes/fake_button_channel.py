from aios.approvals.approval_presenter import ApprovalPresenter
from aios.approvals.batch_presenter import BatchPresenter
from aios.channels.thread_starter import ThreadStarter
from aios.entities.approvals.approval import Approval
from aios.entities.approvals.approval_batch import ApprovalBatch
from aios.entities.conversations.channel_binding import ChannelBinding
from tests.fakes.fake_channel import FakeChannel


class FakeButtonChannel(FakeChannel, ApprovalPresenter, BatchPresenter, ThreadStarter):
    """A chat channel with buttons that can open threads: records what it showed."""

    def __init__(self, name: str = "buttons") -> None:
        super().__init__(name)
        self.presented: list[Approval] = []
        self.batches: list[tuple[ApprovalBatch, list[Approval]]] = []
        self.opened: list[tuple[str, str]] = []

    async def present(self, approval: Approval) -> None:
        self.presented.append(approval)

    async def present_batch(self, batch: ApprovalBatch, approvals: list[Approval]) -> None:
        self.batches.append((batch, approvals))

    async def start_thread(self, address: str, text: str) -> ChannelBinding:
        self.opened.append((address, text))
        return ChannelBinding(channel=self.name, address=address, thread=f"t{len(self.opened)}")
