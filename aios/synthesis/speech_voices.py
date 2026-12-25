class SpeechVoices:
    """The voices OpenAI and Azure OpenAI offer for text-to-speech. Kept to a fixed
    list so a voice name from the browser cannot become an arbitrary string in a
    request to the service."""

    ALL = (
        "alloy",
        "ash",
        "ballad",
        "coral",
        "echo",
        "fable",
        "nova",
        "onyx",
        "sage",
        "shimmer",
    )
    DEFAULT = "alloy"

    @classmethod
    def clean(cls, voice: str | None) -> str:
        """The chosen voice if it is one that exists, else the default."""
        chosen = (voice or "").strip().lower()
        return chosen if chosen in cls.ALL else cls.DEFAULT
