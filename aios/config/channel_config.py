from pydantic import BaseModel, ConfigDict, field_validator


class ChannelConfig(BaseModel):
    """One channel in aios.yaml. Its values (tokens, numbers, addresses) are not
    here: they are Variables in the console, or the environment."""

    model_config = ConfigDict(use_attribute_docstrings=True, extra="forbid")

    enabled: bool = True
    emoji: dict[str, str] = {}
    """Only for `teams`, which shows emoji shortcodes literally: a shortcode without
    the colons and the text to show for it (`arcondis: "🟦"`), for a Slack
    workspace's own emoji or to show a standard one differently. Every standard
    shortcode is turned into its character without this."""

    @field_validator("emoji", mode="before")
    @classmethod
    def _names_without_colons(cls, value: object) -> object:
        if isinstance(value, dict):
            return {str(k).strip().strip(":"): str(v) for k, v in value.items()}
        return value
