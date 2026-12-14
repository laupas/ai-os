from aios.entities.users.channel_account import ChannelAccount
from aios.entities.users.language import Language
from aios.entities.users.permission import Permission
from aios.entities.users.user import User
from aios.storage.collection import Collection
from aios.users.account_index import AccountIndex
from aios.users.authorizer import Authorizer
from aios.users.user_language import UserLanguage


class VoiceGate:
    """Whether a voice note from a channel account is transcribed: only for a user
    with the `voice` permission, since every transcription costs. Decided before
    the audio is fetched, so nothing is spent on anyone else."""

    def __init__(
        self,
        users: Collection[User],
        authorizer: Authorizer,
        languages: UserLanguage | None = None,
    ) -> None:
        self._users = users
        self._authorizer = authorizer
        self._languages = languages or UserLanguage(lambda: Language.EN)

    def allows(self, sender: ChannelAccount) -> bool:
        return self._authorizer.has(self._user(sender), Permission.VOICE)

    def may_be_told(self, sender: ChannelAccount) -> bool:
        """Whether to say why a voice note was not listened to: only to someone who
        may chat. Anybody else hears nothing, as for any message they send."""
        return self._authorizer.has(self._user(sender), Permission.CHAT)

    def language_of(self, sender: ChannelAccount) -> Language:
        """What the sender speaks: the hint for transcribing them, and the language
        of what is said back to them."""
        return self._languages.of(self._user(sender))

    def chosen_language_of(self, sender: ChannelAccount) -> Language | None:
        """Only a language the sender chose themselves; None leaves the transcriber
        to its own setting (Settings → Voice)."""
        user = self._user(sender)
        return user.language if user is not None else None

    def _user(self, sender: ChannelAccount) -> User | None:
        return AccountIndex.user_of(self._users, sender.channel, sender.address)
