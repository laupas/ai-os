from enum import StrEnum


class SpeechProvider(StrEnum):
    """Who turns the reply's text into spoken audio on the voice page."""

    FOLLOW = "follow"
    """The same service as transcription (Settings → Voice): the default, so one
    account serves both ears and voice. Local transcription has no voice, so it
    leaves speech off and the browser's own voices read the reply."""
    OPENAI = "openai"
    AZURE = "azure"
    """Azure OpenAI: a text-to-speech model deployed in one's own Azure account."""
    OFF = "off"
    """No server voice; the browser's built-in voices read the reply."""
