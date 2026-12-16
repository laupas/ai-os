from aios.agents.agent_catalog import AgentCatalog
from aios.agents.skill_catalog import SkillCatalog
from aios.approvals.document_diff import DocumentDiff
from aios.entities.approvals.approval_preview import ApprovalPreview
from aios.entities.approvals.preview_field import PreviewField
from aios.entities.approvals.preview_format import PreviewFormat
from aios.entities.approvals.preview_section import PreviewSection
from aios.entities.skill_proposals.skill_proposal import SkillProposal


class SkillProposalPreview:
    """A proposal as an administrator approves it, laid out like any configuration
    change (`DocumentDiff`): the skill's changes and whole document, then each
    agent whose skills it changes, since granting it is part of the same yes."""

    def __init__(self, skills: SkillCatalog, agents: AgentCatalog) -> None:
        self._skills = skills
        self._agents = agents

    def of(self, proposal: SkillProposal) -> ApprovalPreview:
        skill = proposal.skill
        old = self._skills.get(skill.id)
        change, sections = DocumentDiff.change(
            old.model_dump(mode="json") if old else None, skill.model_dump(mode="json")
        )
        action = "change the skill" if old else "add the skill"
        fields = [
            PreviewField(label="Name", value=skill.id),
            PreviewField(label="Proposed by", value=proposal.agent),
            PreviewField(label="Grants to", value=", ".join(proposal.grant_to)),
            change,
        ]
        if proposal.reason.strip():
            sections = [
                PreviewSection(format=PreviewFormat.TEXT, body=proposal.reason, label="Why"),
                *sections,
            ]
        for name in proposal.grant_to:
            agent = self._agents.get(name)
            if agent is None or skill.id in agent.skills:
                continue
            after = [*agent.skills, skill.id]
            sections.append(
                PreviewSection(
                    format=PreviewFormat.DIFF,
                    body=f"-skills: {agent.skills}\n+skills: {after}",
                    label=f"agents/{name}",
                )
            )
        return ApprovalPreview(
            title=f"Allow ai-os to {action} {skill.id}, proposed by {proposal.agent}?",
            fields=fields,
            sections=sections,
        )
