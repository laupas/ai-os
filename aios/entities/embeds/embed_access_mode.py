from enum import StrEnum


class EmbedAccessMode(StrEnum):
    """How people get into an embedded chat."""

    SIGNED_IN = "signed_in"
    """With the console's login, in a window of its own."""

    ANONYMOUS = "anonymous"
    """Without signing in: every visitor chats as the embed's `guest_user`, each in
    conversations only their own frame sees."""
