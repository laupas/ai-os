class LoginMissing(ValueError):
    """The console is on but `web.auth` says nothing: ai-os does not guess one, since
    the only login that needs no setting lets anyone in as anyone."""

    def __init__(self) -> None:
        super().__init__(
            "web.auth is not set in aios.yaml, so nobody could be told apart on the web "
            "console. Set a login, e.g.\n"
            "  web:\n"
            "    auth:\n"
            "      logins: [password]\n"
            "(or sso, code, a login proxy; `mode: pick` only on a network where everyone "
            "is trusted), or turn the console off with `web: {enabled: false}`"
        )
