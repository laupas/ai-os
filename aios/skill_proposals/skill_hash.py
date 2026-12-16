import hashlib
import json

from aios.entities.skills.skill import Skill


class SkillHash:
    """A fingerprint of a skill as it is, to tell at approval whether it changed
    since it was proposed."""

    @staticmethod
    def of(skill: Skill | None) -> str | None:
        if skill is None:
            return None
        dump = json.dumps(skill.model_dump(mode="json"), sort_keys=True, ensure_ascii=False)
        return hashlib.sha256(dump.encode()).hexdigest()
