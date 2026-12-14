from pydantic import BaseModel, ConfigDict, field_validator


class IconsConfig(BaseModel):
    """The icon in front of the messages ai-os writes itself, as a Slack emoji
    shortcode without the colons (`sparkles`). Slack shows it as it is, Teams as
    the character (`TeamsEmoji`). An empty one leaves the icon out. Applies without
    a restart."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    started: str = "large_green_circle"
    """The owners' notice that ai-os has started."""
    trigger: str = "alarm_clock"
    """A conversation a scheduled trigger opens."""
    webhook: str = "zap"
    """A conversation a trigger called by a webhook opens."""
    workflow: str = "gear"
    """A conversation a workflow run opens."""
    background_agent: str = "robot_face"
    """A conversation an agent starts for another agent (`run_agent`)."""
    update_available: str = "sparkles"
    """The notice that a newer ai-os is available."""
    store_updated: str = "arrows_counterclockwise"
    """Store items that were updated by themselves."""
    store_failed: str = "warning"
    """Store updates that failed."""
    store_available: str = "package"
    """Store items with a newer version, or not updated by themselves."""
    approval: str = "raised_hand"
    """A question that waits for an approval."""
    working: str = "hourglass_flowing_sand"
    """The status of a turn that is still running."""
    done: str = "white_check_mark"
    """The status of a finished turn."""
    voice: str = "studio_microphone"
    """The transcript of a voice note, shown back."""

    @field_validator("*", mode="before")
    @classmethod
    def _without_colons(cls, value: object) -> object:
        if value is None:
            return ""
        return value.strip().strip(":") if isinstance(value, str) else value

    def mark(self, name: str) -> str:
        """The icon for `name` as a shortcode followed by a space, or nothing."""
        code = getattr(self, name)
        return f":{code}: " if code else ""
