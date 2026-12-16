from aios.skill_proposals.proposal_check import ProposalCheck
from aios.skill_proposals.skill_proposal_error import SkillProposalError


class ProposalScreen:
    """Refuses a proposal that carries a secret, personal data or a person ai-os
    knows. It refuses rather than strips: text cut out of a method can leave
    instructions that read well and are wrong, and the administrator would approve
    what nobody wrote. The agent is told what kind of thing it was, never the value,
    and rewrites it with placeholders."""

    def __init__(self, checks: list[ProposalCheck]) -> None:
        self._checks = checks

    def screen(self, parts: dict[str, str]) -> None:
        """`parts` by what they are (`content`, `reason`), all checked."""
        found: dict[str, list[str]] = {}
        for label, text in parts.items():
            for check in self._checks:
                for kind in check.findings(text):
                    found.setdefault(kind, [])
                    if label not in found[kind]:
                        found[kind].append(label)
        if not found:
            return
        listed = "; ".join(f"{kind} (in {', '.join(labels)})" for kind, labels in found.items())
        raise SkillProposalError(
            f"Not proposed: it contains {listed}. A skill is a method anyone may be given: "
            "write placeholders such as <recipient>, <account> or ${API_KEY} instead of "
            "real values. Facts about a person or about this user belong in memories, not "
            "in a skill."
        )
