from enum import StrEnum

_NAMES = {
    "en": "English",
    "de": "German",
    "fr": "French",
    "it": "Italian",
    "pl": "Polish",
}


class Language(StrEnum):
    """A language ai-os speaks: the console's, and the one it writes to a user in.
    The value is the ISO 639-1 code, which is also what speech recognition takes."""

    EN = "en"
    DE = "de"
    FR = "fr"
    IT = "it"
    PL = "pl"

    @property
    def english_name(self) -> str:
        """For prompts, which are written in English."""
        return _NAMES[self.value]
