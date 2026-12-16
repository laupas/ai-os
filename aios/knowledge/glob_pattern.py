import re


class GlobPattern:
    """A glob over a relative path: `*` and `?` stay inside one folder, `**/`
    stands for any number of folders (none too). Case-insensitive."""

    def __init__(self, pattern: str) -> None:
        self._regex = re.compile(self._translate(pattern.strip().lstrip("/")), re.IGNORECASE)

    def matches(self, relative: str) -> bool:
        return self._regex.fullmatch(relative) is not None

    @staticmethod
    def _translate(pattern: str) -> str:
        out = []
        i = 0
        while i < len(pattern):
            if pattern.startswith("**/", i):
                out.append("(?:.*/)?")
                i += 3
            elif pattern.startswith("**", i):
                out.append(".*")
                i += 2
            elif pattern[i] == "*":
                out.append("[^/]*")
                i += 1
            elif pattern[i] == "?":
                out.append("[^/]")
                i += 1
            else:
                out.append(re.escape(pattern[i]))
                i += 1
        return "".join(out)
