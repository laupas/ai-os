class PlainText:
    """Bytes that are text: UTF-8 (a BOM allowed) and no NUL. The test Markdown and
    text files have to pass, so a binary renamed `.txt` is not indexed."""

    @staticmethod
    def decode(data: bytes) -> str | None:
        if b"\x00" in data[:65536]:
            return None
        try:
            return data.decode("utf-8-sig")
        except UnicodeDecodeError:
            return None
