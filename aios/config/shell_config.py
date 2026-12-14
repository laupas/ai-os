from pydantic import BaseModel, ConfigDict, Field


class ShellConfig(BaseModel):
    """A terminal into ai-os's own container, in the console (Settings → Shell).
    For administrators, and only while switched on.

    The shell runs as the user ai-os runs as: it can read whatever ai-os can, the
    data directory and its secrets included. Its environment is a short list of
    harmless variables, not ai-os's, but that only keeps secrets off the screen; it
    is no boundary. Every session is in the audit trail.
    """

    model_config = ConfigDict(use_attribute_docstrings=True)

    enabled: bool = False
    """Offer the shell to administrators. Applies at once; open sessions stay until
    they end."""
    idle_minutes: int = Field(default=30, ge=1, le=24 * 60)
    """A session without a keystroke for this long is closed."""
