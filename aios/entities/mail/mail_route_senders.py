from enum import StrEnum


class MailRouteSenders(StrEnum):
    """Whose mail a route takes."""

    USERS = "users"
    """Known users (a `mail` account) with the chat right; a run acts as them."""
    ANYONE = "anyone"
    """Any authenticated sender, e.g. vendors mailing invoices. Only for a workflow
    route, run as the route's `run_as`, and never answered by mail."""
