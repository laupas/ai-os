import pytest
from aios_runner.credential_opener import CredentialOpener
from cryptography.exceptions import InvalidTag

from aios.runners.credential_sealer import CredentialSealer


def test_only_the_runner_opens_what_was_sealed_for_it() -> None:
    private, public = CredentialOpener.new_key()
    other_private, _ = CredentialOpener.new_key()

    sealed = CredentialSealer.seal(public, {"CLAUDE_CODE_OAUTH_TOKEN": "sk-secret"})

    assert "sk-secret" not in sealed
    assert CredentialOpener(private).open(sealed) == {"CLAUDE_CODE_OAUTH_TOKEN": "sk-secret"}
    with pytest.raises(InvalidTag):
        CredentialOpener(other_private).open(sealed)


def test_every_seal_differs() -> None:
    _, public = CredentialOpener.new_key()
    assert CredentialSealer.seal(public, {"a": "b"}) != CredentialSealer.seal(public, {"a": "b"})


def test_a_key_must_be_an_x25519_key() -> None:
    _, public = CredentialOpener.new_key()
    assert CredentialSealer.valid_key(public)
    assert not CredentialSealer.valid_key("bm90IGEga2V5")
    assert not CredentialSealer.valid_key("not base64 at all!")
