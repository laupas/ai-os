from enum import StrEnum


class Phrase(StrEnum):
    """A fixed sentence ai-os says on a channel by itself, not written by an agent.
    `Phrases` has it in each language."""

    NOT_ALLOWED = "not_allowed"
    STOPPED = "stopped"
    NO_IMAGE = "no_image"
    NO_VOICE = "no_voice"
    NO_VOICE_RIGHT = "no_voice_right"
    AI_FOOTER = "ai_footer"
    OVER_BUDGET = "over_budget"
    BUDGET_WARNING = "budget_warning"
    BUDGET_ESTIMATED = "budget_estimated"
    STEER_TAKEN = "steer_taken"
    STEER_AFTER_QUESTION = "steer_after_question"
