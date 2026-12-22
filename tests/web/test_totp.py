from datetime import UTC, datetime

from aios.web.login.totp import Totp

# RFC 6238, appendix B: the SHA-1 secret "12345678901234567890", six digits.
SECRET = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"


def test_codes_match_the_rfc_vectors() -> None:
    assert Totp.code(SECRET, Totp.step_at(datetime.fromtimestamp(59, UTC))) == "287082"
    assert Totp.code(SECRET, Totp.step_at(datetime.fromtimestamp(1111111109, UTC))) == "081804"


def test_a_code_counts_near_now_and_only_after_the_last_step() -> None:
    at = datetime.fromtimestamp(1111111109, UTC)
    step = Totp.step_at(at)
    assert Totp.match(SECRET, "081 804", at) == step
    assert Totp.match(SECRET, Totp.code(SECRET, step - 1), at) == step - 1
    assert Totp.match(SECRET, Totp.code(SECRET, step - 2), at) is None
    assert Totp.match(SECRET, "081804", at, after_step=step) is None
    assert Totp.match(SECRET, "abcdef", at) is None


def test_new_secrets_differ_and_the_uri_names_the_account() -> None:
    assert Totp.new_secret() != Totp.new_secret()
    assert Totp.uri("ABC", "bob@example.com").startswith("otpauth://totp/ai-os%3Abob%40example.com")
