from typing import Any

from pydantic import BaseModel, ValidationError

from aios.entities.agents.agent import Agent
from aios.entities.skills.skill import Skill
from aios.store.store_kind import StoreKind


class StoreDocuments:
    """An agent's or a skill's document in one form, whatever wrote it (a source, a
    save here, an older version), so that two can be compared field by field."""

    MODELS: dict[StoreKind, type[BaseModel]] = {StoreKind.AGENT: Agent, StoreKind.SKILL: Skill}

    @classmethod
    def normal(cls, kind: StoreKind, document: dict[str, Any]) -> dict[str, Any] | None:
        """None for a kind that is not compared so, or a document that does not read."""
        model = cls.MODELS.get(kind)
        if model is None:
            return None
        try:
            return model.model_validate(document).model_dump(mode="json")
        except (ValidationError, ValueError):
            return None
