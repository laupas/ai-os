from pydantic import BaseModel, ConfigDict, Field


class SkillProposalsConfig(BaseModel):
    """Skills agents propose (`propose_skill`), in `skill_proposals:` of aios.yaml.
    Read on every proposal, so a change needs no restart."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    max_open: int = Field(5, ge=0)
    """Proposals waiting for an administrator at the same time, from all agents
    together. A proposal beyond it is refused, so agents cannot flood the approvers.
    0 refuses every proposal."""
    max_age_days: int = Field(30, ge=1)
    """An open proposal nobody answered for this long expires and stops counting."""
