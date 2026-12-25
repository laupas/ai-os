from collections.abc import Iterable

from aios.channels.channel_catalog import ChannelCatalog
from aios.config.sso_provider import SsoProvider
from aios.engine.claude_credentials import VARIABLES as CLAUDE
from aios.imaging.image_settings import ImageSettings
from aios.knowledge.knowledge_settings import KnowledgeSettings
from aios.synthesis.speech_settings import SpeechSettings
from aios.transcription.transcription_settings import TranscriptionSettings
from aios.variables.variable_resolver import RESERVED


class SettingsVariables:
    """The variables ai-os reads for itself, which only an administrator sets.

    ai-os takes its own settings from a console variable before the environment
    (`VariableResolver.value_of`): Claude's credentials, the channels' values, the
    transcription service and the sign-in providers' client secrets. The pages
    that set them are for administrators, so `/api/variables` must not set them
    either: whoever could would point dictation at a server of their own, or turn
    every chat onto another Claude account. So are ai-os's own secrets
    (`RESERVED`) and every `AIOS_` name.
    """

    PREFIX = "AIOS_"

    def __init__(self, channels: ChannelCatalog, sso: Iterable[SsoProvider]) -> None:
        self._channels = channels
        self._sso = list(sso)

    def includes(self, name: str) -> bool:
        return name.startswith(self.PREFIX) or name in self.names()

    def names(self) -> set[str]:
        return {
            *RESERVED,
            *CLAUDE.values(),
            *TranscriptionSettings.names(),
            *SpeechSettings.names(),
            *ImageSettings.names(),
            *KnowledgeSettings.names(),
            *(f.variable for c in self._channels.all() for f in c.fields),
            *(p.client_secret_variable for p in self._sso if p.client_secret_variable),
        }
