import base64
import json

from aios.connectors.connector_account_reader import ConnectorAccountReader
from aios.entities.connectors.connector_account import ConnectorAccount


def id_token(claims: dict) -> str:
    """An unsigned id_token with these claims; the reader only shows what it reads."""

    def part(value: dict) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    return f"{part({'alg': 'RS256'})}.{part(claims)}.signature"


def test_a_connector_names_the_account_itself() -> None:
    answer = {
        "access_token": "x",
        "account": {"name": "Ada Lovelace", "details": {"Employee": "1234", "Grade": 7}},
    }
    assert ConnectorAccountReader.read(answer) == ConnectorAccount(
        name="Ada Lovelace",
        details={"Employee": "1234"},  # only text is kept
    )


def test_an_id_token_gives_the_name_and_address() -> None:
    claims = {"name": "Ada Lovelace", "preferred_username": "ada@example.com", "oid": "1"}
    assert ConnectorAccountReader.read({"id_token": id_token(claims)}) == ConnectorAccount(
        name="Ada Lovelace", details={"Email": "ada@example.com"}
    )
    only_address = ConnectorAccountReader.read({"id_token": id_token({"email": "ada@x.org"})})
    assert only_address == ConnectorAccount(name="ada@x.org")


def test_what_cannot_be_read_is_no_account() -> None:
    assert ConnectorAccountReader.read({"access_token": "x"}) is None
    assert ConnectorAccountReader.read({"id_token": "not-a-jwt"}) is None
    assert ConnectorAccountReader.read({"id_token": "a.!!!.c"}) is None
    assert ConnectorAccountReader.read({"id_token": id_token({"sub": "1"})}) is None
    assert ConnectorAccountReader.read({"account": {"name": " "}}) is None


def test_long_values_and_many_details_are_cut() -> None:
    details = {f"Label {n}": "v" * 500 for n in range(10)}
    account = ConnectorAccountReader.read({"account": {"name": "n" * 500, "details": details}})
    assert account is not None and len(account.name) == 120
    assert len(account.details) == 6 and all(len(v) == 120 for v in account.details.values())
