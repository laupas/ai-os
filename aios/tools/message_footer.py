from collections.abc import Callable

from aios.channels.phrase import Phrase
from aios.channels.phrases import Phrases
from aios.config.ai_notice_config import DEFAULT_FOOTER, AiNoticeConfig
from aios.entities.users.language import Language


class MessageFooter:
    """Puts the AI notice of aios.yaml (`ai_notice.message_footer`) below a message
    an agent sends to someone, read anew for each message. The default footer is
    written in the recipient's language; one set in aios.yaml is used as it is."""

    def __init__(self, notice: Callable[[], AiNoticeConfig]) -> None:
        self._notice = notice

    def add(self, text: str, user_name: str, language: Language = Language.EN) -> str:
        footer = self._notice().message_footer.strip()
        if not footer:
            return text
        if footer == DEFAULT_FOOTER:
            footer = Phrases.text(Phrase.AI_FOOTER, language)
        return f"{text.rstrip()}\n\n_{footer.replace('{user}', user_name)}_"
