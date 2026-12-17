from aios.entities.users.channel_account import ChannelAccount
from aios.users.acting_user import ActingUser


class WebCaller(ActingUser):
    """The user behind a request, with the web account they came in on."""

    account: ChannelAccount
    token_id: str | None = None
    """The API token the request came with (its public id); None: the console's
    own sign-in."""
