import re

from aios.channels.mail.split_text import SplitText

STARTS = [
    re.compile(r"^>"),
    re.compile(r"^On .{3,200}wrote:\s*$", re.IGNORECASE),
    re.compile(r"^Am .{3,200}schrieb.{0,80}:\s*$", re.IGNORECASE),
    re.compile(r"^Le .{3,200}a écrit\s*:\s*$", re.IGNORECASE),
    re.compile(r"^Il .{3,200}ha scritto\s*:\s*$", re.IGNORECASE),
    re.compile(
        r"^-{2,}\s*(Original Message|Ursprüngliche Nachricht|Forwarded message|"
        r"Weitergeleitete Nachricht|Message d'origine|Messaggio originale)\s*-{2,}",
        re.IGNORECASE,
    ),
    re.compile(r"^Begin forwarded message:", re.IGNORECASE),
    re.compile(r"^_{10,}\s*$"),
    re.compile(r"^(From|Von|De|Da|Od)\s*:\s*\S.*$"),
]
SIGNATURE = re.compile(r"^-- ?$")


class QuoteSplitter:
    """Finds where a mail's own text ends: at the first quoted line, a "On … wrote:"
    line in the usual languages, the head of a forwarded or Outlook-quoted mail,
    or the signature separator. Everything from there on is not the sender's
    request now, however it reads."""

    @staticmethod
    def split(text: str) -> SplitText:
        lines = text.replace("\r\n", "\n").split("\n")
        for i, line in enumerate(lines):
            stripped = line.strip()
            if SIGNATURE.match(line.rstrip()) or any(p.match(stripped) for p in STARTS):
                return SplitText(
                    own="\n".join(lines[:i]).strip(), rest="\n".join(lines[i:]).strip()
                )
        return SplitText(own=text.strip())
