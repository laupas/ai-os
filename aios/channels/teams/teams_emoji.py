import re

import emoji

_SHORTCODE = re.compile(r":([a-z0-9_+-]+):")
_FLAG = re.compile(r"flag-([a-z]{2})")
_SLACK_ONLY = {
    "simple_smile": "🙂",
    "rain_cloud": "🌧️",
    "shopping_trolley": "🛒",
    "male-technologist": "👨‍💻",
    "female-technologist": "👩‍💻",
    "large_red_square": "🟥",
    "large_orange_square": "🟧",
    "large_yellow_square": "🟨",
    "large_green_square": "🟩",
    "large_blue_square": "🟦",
    "large_purple_square": "🟪",
    "large_brown_square": "🟫",
}


class TeamsEmoji:
    """Turns emoji shortcodes (`:sparkles:`, as Slack writes them and as ai-os and
    agents use them) into the characters, as Teams shows shortcodes literally.

    Looked up in `extra` first (`channels.teams.emoji` in aios.yaml: for a Slack
    workspace's own emoji, or to show a name differently), then in GitHub's and
    Slack's names, then in Unicode's (CLDR) names. A shortcode nothing knows is
    left as it is."""

    def __init__(self, extra: dict[str, str] | None = None) -> None:
        self._extra = {name.strip(":"): text for name, text in (extra or {}).items()}

    def convert(self, text: str) -> str:
        return _SHORTCODE.sub(lambda m: self.character(m.group(1)) or m.group(0), text)

    def character(self, name: str) -> str | None:
        """The text for the shortcode `name` (without colons), or None."""
        if name in self._extra:
            return self._extra[name]
        if name in _SLACK_ONLY:
            return _SLACK_ONLY[name]
        if flag := _FLAG.fullmatch(name):
            return "".join(chr(0x1F1E6 + ord(c) - ord("a")) for c in flag.group(1))
        names = [name, name.replace("-", "_")]
        if name.startswith("large_") and name.endswith("_circle"):
            names.append(name.removeprefix("large_"))
        for candidate in names:
            for language in ("alias", "en"):
                found = emoji.emojize(f":{candidate}:", language=language)
                if found != f":{candidate}:":
                    return found
        return None
