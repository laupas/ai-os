from pydantic import BaseModel


class ConnectorAccount(BaseModel):
    """Who a sign-in is, as the service or its identity provider names them (a
    name, and a few labelled details such as an email or an employee number).

    Shown in the console beside the sign-in it belongs to, to that account's user
    only (and the shared one to whoever manages connectors). Personal data, not a
    secret; never a reason to allow or refuse anything. Gone with the sign-in."""

    name: str
    details: dict[str, str] = {}
