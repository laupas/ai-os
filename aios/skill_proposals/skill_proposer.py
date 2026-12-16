import logging
from collections.abc import Callable

from aios.agents.agent_catalog import AgentCatalog
from aios.agents.catalog_error import CatalogError
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.approval_service import ApprovalService
from aios.common.clock import Clock
from aios.common.id_generator import IdGenerator
from aios.config.skill_proposals_config import SkillProposalsConfig
from aios.entities.conversations.channel_binding import ChannelBinding
from aios.entities.skill_proposals.skill_proposal import SkillProposal
from aios.entities.skills.skill import Skill
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.skill_proposals.open_skill_proposals import OpenSkillProposals
from aios.skill_proposals.proposal_screen import ProposalScreen
from aios.skill_proposals.skill_hash import SkillHash
from aios.skill_proposals.skill_proposal_error import SkillProposalError
from aios.skill_proposals.skill_proposal_notifier import SkillProposalNotifier
from aios.skill_proposals.skill_proposal_preview import SkillProposalPreview
from aios.skill_proposals.skill_proposal_request import SkillProposalRequest
from aios.storage.collection import Collection

log = logging.getLogger(__name__)


class SkillProposer:
    """Takes an agent's proposal for a skill and puts it to an administrator,
    without waiting: the turn goes on, and nothing changes until the answer
    (`SkillProposalApplier`).

    Refused, with the reason for the agent: a skill the catalog would refuse, no
    agent or an unknown one to give it to, one that changes nothing, a secret or
    personal data (`ProposalScreen`), a second open proposal for the same skill, and
    any beyond `skill_proposals.max_open`.
    """

    def __init__(
        self,
        skills: SkillCatalog,
        agents: AgentCatalog,
        proposals: Collection[SkillProposal],
        open_proposals: OpenSkillProposals,
        screen: ProposalScreen,
        preview: SkillProposalPreview,
        approvals: ApprovalService,
        notifier: SkillProposalNotifier,
        config: Callable[[], SkillProposalsConfig],
        clock: Clock,
        ids: IdGenerator,
    ) -> None:
        self._skills = skills
        self._agents = agents
        self._proposals = proposals
        self._open = open_proposals
        self._screen = screen
        self._preview = preview
        self._approvals = approvals
        self._notifier = notifier
        self._config = config
        self._clock = clock
        self._ids = ids

    async def propose(
        self,
        request: SkillProposalRequest,
        agent: str | None,
        user: User,
        conversation_id: str,
        binding: ChannelBinding,
    ) -> str:
        if agent is None:
            raise SkillProposalError("Only a known agent may propose a skill.")
        skill = Skill(
            id=request.name.strip(), description=request.description, content=request.content
        )
        try:
            self._skills.check(skill)
        except CatalogError as exc:
            raise SkillProposalError(f"Not proposed: {exc}.") from exc
        grant_to = list(dict.fromkeys(a.strip() for a in request.agents if a.strip()))
        if not grant_to:
            raise SkillProposalError("Not proposed: name at least one agent to give it to.")
        unknown = [a for a in grant_to if self._agents.get(a) is None]
        if unknown:
            raise SkillProposalError(f"Not proposed: there is no agent {', '.join(unknown)}.")
        self._screen.screen(
            {
                "name": skill.id,
                "description": skill.description,
                "content": skill.content,
                "reason": request.reason,
            }
        )
        existing = self._skills.get(skill.id)
        if existing == skill and all(skill.id in self._agent_skills(a) for a in grant_to):
            raise SkillProposalError(
                "Not proposed: the skill and its agents are like that already."
            )
        waiting = await self._open.all()
        if any(p.skill.id == skill.id for p in waiting):
            raise SkillProposalError(
                f"Not proposed: a proposal for {skill.id} already waits for an administrator."
            )
        limit = self._config().max_open
        if len(waiting) >= limit:
            raise SkillProposalError(
                f"Not proposed: {len(waiting)} proposals already wait for an administrator, "
                f"the most there may be ({limit}). Try again once they are answered."
            )
        proposal = SkillProposal(
            id=self._ids.new_id(),
            skill=skill,
            grant_to=grant_to,
            reason=request.reason.strip(),
            agent=agent,
            user_id=user.id,
            conversation_id=conversation_id,
            base_hash=SkillHash.of(existing),
            created_at=self._clock.now(),
        )
        preview = self._preview.of(proposal)
        approval = await self._approvals.submit(
            conversation_id,
            binding,
            preview.text(),
            proposal.subject,
            Permission.ADMINISTER,
            preview,
        )
        await self._proposals.put(proposal.model_copy(update={"approval_id": approval.id}))
        try:
            await self._notifier.notify(
                f"{agent} proposes {'a new version of ' if existing else ''}the skill "
                f"{skill.id} for {', '.join(grant_to)}. Review it under Approvals in the "
                "console."
            )
        except Exception:
            log.exception("could not tell the owners about skill proposal %s", proposal.id)
        return (
            f"Proposed {skill.id} for {', '.join(grant_to)}. An administrator decides; nothing "
            "changes until then. Do not wait for it: carry on with the user's request."
        )

    def _agent_skills(self, name: str) -> list[str]:
        agent = self._agents.get(name)
        return agent.skills if agent else []
