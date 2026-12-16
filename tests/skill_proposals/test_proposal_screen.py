import pytest

from aios.entities.variables.variable import Variable
from aios.skill_proposals.skill_proposal_error import SkillProposalError
from tests.skill_proposals.proposal_world import METHOD, ProposalWorld


async def _refused(w: ProposalWorld, text: str) -> str:
    with pytest.raises(SkillProposalError) as refused:
        w.screen.screen({"content": text})
    return str(refused.value)


async def test_a_method_with_placeholders_passes(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    w.screen.screen(
        {
            "content": METHOD
            + "Use ${API_KEY}, `token: <token>` and write to user@example.com.\n"
            + "Dates such as 2026-12-16 and version 2.41.0 are fine, so is order 12345.\n",
            "reason": "Admin checks first; the user asked for a summary.",
        }
    )


@pytest.mark.parametrize(
    "secret",
    [
        "sk-ant-api03-AbCdEfGhIjKlMnOpQrStUv",
        "ghp_ABCDEFGHIJKLMNOPQRSTuvwxyz0123456789",
        "github_pat_11ABCDEFG0123456789_abcdefghijklmnop",
        "xoxb-1234567890-abcdefghij",
        "AKIAIOSFODNN7EXAMPLE",
        "-----BEGIN OPENSSH PRIVATE KEY-----",
        "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxMjM0NTY3ODkwIn0.dozjgNryP4J3jVmNHl0w5N_XgL0n3I9PlFUP0THsR8U",
        "api_key: a8f5f167f44f4964e6c998dee827110c",
        'password = "Hunter2Hunter2"',
        "use Q2xhdWRlIGlzIGEgZ29vZCBhc3Npc3RhbnQgaW5kZWVk0 as the header",
    ],
)
async def test_secrets_are_refused_by_their_look_and_never_repeated(tmp_path, secret) -> None:
    w = await ProposalWorld(tmp_path).setup()
    reason = await _refused(w, f"Step 2: {secret}\n")
    assert "Not proposed" in reason and "placeholders" in reason
    assert secret not in reason


async def test_the_value_of_a_stored_secret_is_refused(tmp_path, monkeypatch) -> None:
    w = await ProposalWorld(tmp_path).setup()
    await w.variables.put(Variable(id="SHOP_PIN", value=w.box.encrypt("plainwords"), secret=True))
    assert "a secret ai-os keeps" in await _refused(w, "Log in with plainwords first.")
    monkeypatch.setenv("SOME_SERVICE_TOKEN", "alsoplainwords")
    assert "a secret ai-os keeps" in await _refused(w, "Send alsoplainwords along.")


@pytest.mark.parametrize(
    ("text", "kind"),
    [
        ("Write to hans.muster@gmail.com.", "an email address"),
        ("Call +41 79 123 45 67 when done.", "a phone number"),
        ("Call 079 123 45 67 when done.", "a phone number"),
        ("Pay to CH93 0076 2011 6238 5295 7.", "a bank account number (IBAN)"),
        ("Charge 4111 1111 1111 1111.", "a card number"),
    ],
)
async def test_personal_data_is_refused(tmp_path, text, kind) -> None:
    w = await ProposalWorld(tmp_path).setup()
    assert kind in await _refused(w, text)


async def test_people_ai_os_knows_are_refused_by_name_alias_and_account(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    person = "the name of a person ai-os knows"
    assert person in await _refused(w, "Send it to Bob on Fridays.")
    assert person in await _refused(w, "Edi wants it short.")  # Bob's alias
    account = "an account of a person ai-os knows"
    assert account in await _refused(w, "Signal +41000000002 at the end.")
    # A word that only contains a name is not the name.
    w.screen.screen({"content": "Bobsled results go in the table."})


async def test_the_refusal_says_where_each_kind_was(tmp_path) -> None:
    w = await ProposalWorld(tmp_path).setup()
    with pytest.raises(SkillProposalError) as refused:
        w.screen.screen({"content": "Mail anna@corp.ch.", "reason": "Alice asked."})
    assert "an email address (in content)" in str(refused.value)
    assert "a person ai-os knows (in reason)" in str(refused.value)
    assert "memories" in str(refused.value)
