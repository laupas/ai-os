from enum import StrEnum


class SpeechProvider(StrEnum):
    """Who turns the reply's text into spoken audio in voice mode and the chats."""

    OPENAI = "openai"
    AZURE = "azure"
    """Azure OpenAI: a text-to-speech model deployed in one's own Azure account."""
    OFF = "off"
    """No server voice; the browser's built-in voices read the reply. The default
    until an administrator picks a speech service."""
