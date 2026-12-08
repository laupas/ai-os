from typing import Literal

from pydantic import BaseModel, Field


class EmbedAppearance(BaseModel):
    """How an embedded chat looks: the frame's colours and header, and the chat
    button the script puts on a page. The script's data-* attributes, where set,
    win over the button's values here."""

    mode: Literal["system", "light", "dark"] = "system"
    accent: Literal["indigo", "blue", "teal", "green", "orange", "rose", "graphite"] = "indigo"
    """One of the console's colour themes (THEMES in web/src/lib/theme.ts)."""
    show_header: bool = True
    """The title bar with the conversation list and new conversation buttons."""
    placeholder: str = Field(default="", max_length=100)
    """The message box's hint; empty: "Message ai-os…"."""
    button_label: str = Field(default="Chat", max_length=40)
    button_color: str = Field(default="#4f46e5", pattern=r"^#[0-9a-fA-F]{6}$")
    button_position: Literal["right", "left"] = "right"
    panel_width: int = Field(default=400, ge=280, le=1200)
    panel_height: int = Field(default=640, ge=320, le=1400)
