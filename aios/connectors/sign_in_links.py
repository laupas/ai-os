from urllib.parse import quote


class SignInLinks:
    """The console address that signs the user in to a connector with their own
    account and then goes on with the conversation that asked: an agent hands it
    out when a turn goes without a connector the user has not signed in to.

    The link carries no secret: it only starts a sign-in in the console, for
    whoever is signed in there, and the conversation continues only for a user who
    takes part in it (`ConversationContinuer`)."""

    def __init__(self, public_url: str | None) -> None:
        self._public_url = public_url

    def of(self, connector: str, conversation_id: str) -> str | None:
        """None without `web.public_url`: there is no address to give."""
        if not self._public_url:
            return None
        parts = "/".join(quote(p, safe="") for p in ("sign-in", connector, conversation_id))
        return f"{self._public_url.rstrip('/')}/#/{parts}"
