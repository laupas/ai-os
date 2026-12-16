import pytest

from aios.common.secret_scanner import SecretScanner

SCANNER = SecretScanner()


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("my password is hunter2!", "password"),
        ("Passwort: Sommerferien", "password"),
        ("the wifi pwd=Tr0ub4dor&3", "password"),
        ("api key: 9f8e7d6c5b4a", "password"),
        ("use sk-ant-api03-AbCdEfGhIjKlMnOpQrStUvWx to call it", "API key"),
        ("AKIAIOSFODNN7EXAMPLE", "AWS key"),
        ("ghp_abcdefghijklmnopqrstuvwxyz0123456789", "GitHub token"),
        ("xoxb-1234567890-abcdefghij", "Slack token"),
        ("Authorization: Bearer abcdefghijklmnopqrstuvwxyz012345", "bearer token"),
        ("eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N", "token"),
        ("-----BEGIN RSA PRIVATE KEY-----\nMIIEow\n-----END RSA PRIVATE KEY-----", "private key"),
        ("your verification code is 482913", "one-time code"),
        ("IBAN CH93 0076 2011 6238 5295 7", "IBAN"),
        ("card 4111 1111 1111 1111, expires 12/29", "card number"),
    ],
)
def test_credentials_are_found_and_redacted(text: str, kind: str) -> None:
    assert kind in SCANNER.find(text)
    redacted = SCANNER.redact(text)
    assert "[redacted]" in redacted
    assert SCANNER.find(redacted) == []


@pytest.mark.parametrize(
    "text",
    [
        "Prefers meetings after 10:00 and replies in German.",
        "Call Anna on +41 79 123 45 67, she lives at Baselstrasse 12, 4125 Riehen.",
        "Invoice 2026-0042 over CHF 1234.50 is due on 2026-12-31.",
        "The token is used for signing in; the API key is in 1Password.",
        "zip code 4125",
        "password: none",
        # check digits that do not add up are just numbers
        "CH93 0076 2011 6238 5295 8",
        "4111 1111 1111 1112",
    ],
)
def test_ordinary_text_is_left_alone(text: str) -> None:
    assert SCANNER.find(text) == []
    assert SCANNER.redact(text) == text


def test_several_secrets_in_one_text_are_all_redacted() -> None:
    text = "pin is 1234 and the card 4111 1111 1111 1111; meet at 9."
    assert SCANNER.redact(text) == "[redacted] and the card [redacted]; meet at 9."
