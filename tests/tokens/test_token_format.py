import pytest

from aios.entities.tokens.token_kind import TokenKind
from aios.tokens.token_format import CHECK_LENGTH, RANDOM_LENGTH, TokenFormat


@pytest.mark.parametrize("kind", list(TokenKind))
def test_a_token_says_its_kind_and_carries_a_check(kind: TokenKind) -> None:
    token = TokenFormat.new(kind)
    prefix = f"aios_{kind.value}_"
    assert token.startswith(prefix)
    assert len(token) == len(prefix) + RANDOM_LENGTH + CHECK_LENGTH
    assert token[len(prefix) :].isalnum()
    assert TokenFormat.kind_of(token) is kind


def test_tokens_are_not_repeated() -> None:
    assert len({TokenFormat.new(TokenKind.MCP) for _ in range(200)}) == 200


def test_a_typo_or_a_made_up_token_fails_the_check() -> None:
    token = TokenFormat.new(TokenKind.MCP)
    last = token[-1]
    typo = token[:-1] + ("a" if last != "a" else "b")
    changed = token[:20] + ("x" if token[20] != "x" else "y") + token[21:]
    for bad in (typo, changed, "aios_wrong", "", token + "a", "Bearer " + token):
        assert TokenFormat.kind_of(bad) is None


def test_a_token_cannot_be_passed_off_as_another_kind() -> None:
    token = TokenFormat.new(TokenKind.EMBED)
    relabelled = token.replace("aios_emb_", "aios_mcp_", 1)
    assert TokenFormat.kind_of(relabelled) is None  # the check covers the kind too


def test_an_unknown_kind_is_refused() -> None:
    assert TokenFormat.kind_of("aios_zzz_" + "a" * (RANDOM_LENGTH + CHECK_LENGTH)) is None


def test_only_the_hash_is_stored() -> None:
    token = TokenFormat.new(TokenKind.TRIGGER)
    digest = TokenFormat.hash(token)
    assert len(digest) == 64 and token not in digest
