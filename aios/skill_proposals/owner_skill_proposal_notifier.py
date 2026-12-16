from aios.channels.channel_directory import ChannelDirectory
from aios.channels.owner_notice import OwnerNotice
from aios.entities.users.user import User
from aios.skill_proposals.skill_proposal_notifier import SkillProposalNotifier
from aios.storage.collection import Collection


class OwnerSkillProposalNotifier(SkillProposalNotifier):
    """Tells each owner, where they chose to get ai-os's own notices, as the store's
    update check does (`OwnerNotice`). The proposal itself is answered in the
    console's Approvals."""

    def __init__(self, users: Collection[User], channels: ChannelDirectory) -> None:
        self._owners = OwnerNotice(users, channels)

    async def notify(self, text: str) -> None:
        await self._owners.send(text)
