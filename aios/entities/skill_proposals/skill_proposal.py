from datetime import datetime

from pydantic import BaseModel

from aios.entities.skill_proposals.skill_proposal_status import SkillProposalStatus
from aios.entities.skills.skill import Skill

_SUBJECT = "skill-proposal:"


class SkillProposal(BaseModel):
    """A skill an agent proposed after a task, or a new version of one, with the
    agents that should get it. Nothing of it is configuration until an
    administrator approves it; then it is one commit (`SkillProposalApplier`).

    Kept in the data dir, never in the configuration repository.
    """

    id: str
    skill: Skill
    grant_to: list[str]
    """The agents that get the skill when it is approved."""
    reason: str = ""
    """What worked, in the agent's words, for the administrator."""
    agent: str
    """The agent that proposed it."""
    user_id: str
    """The user whose turn it was."""
    conversation_id: str
    base_hash: str | None = None
    """The skill as it was when proposed (`SkillHash`); None for a
    new one. A different skill at approval means the proposal is stale."""
    approval_id: str | None = None
    status: SkillProposalStatus = SkillProposalStatus.OPEN
    created_at: datetime
    decided_by: str | None = None
    decided_at: datetime | None = None

    @property
    def subject(self) -> str:
        """Its approval's `subject`."""
        return _SUBJECT + self.id

    @staticmethod
    def id_in(subject: str | None) -> str | None:
        """The proposal an approval's `subject` names, or None for another subject."""
        if subject is None or not subject.startswith(_SUBJECT):
            return None
        return subject.removeprefix(_SUBJECT)
