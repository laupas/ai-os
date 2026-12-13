from pydantic import BaseModel, ConfigDict

DEFAULT_FOOTER = "Written by an AI assistant on behalf of {user}."


class AiNoticeConfig(BaseModel):
    """How ai-os tells people that a text came from an AI (EU AI Act, Art. 50)."""

    model_config = ConfigDict(use_attribute_docstrings=True)

    message_footer: str = DEFAULT_FOOTER
    """Added below every message `send_message` sends, so its recipient knows an AI
    wrote it. `{user}` is the person the agent works for. Empty turns it off: do so
    only where every recipient knows anyway."""
