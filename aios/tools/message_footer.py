from collections.abc import Callable

from aios.config.ai_notice_config import AiNoticeConfig


class MessageFooter:
    """Puts the AI notice of aios.yaml (`ai_notice.message_footer`) below a message
    an agent sends to someone, read anew for each message."""

    def __init__(self, notice: Callable[[], AiNoticeConfig]) -> None:
        self._notice = notice

    def add(self, text: str, user_name: str) -> str:
        footer = self._notice().message_footer.strip()
        if not footer:
            return text
        return f"{text.rstrip()}\n\n_{footer.replace('{user}', user_name)}_"
