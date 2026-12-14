import pytest

from tests.web.console import ALICE, BOB, Console

KEYS = (
    "OPENAI_API_KEY",
    "AIOS_IMAGE_PROVIDER",
    "AIOS_IMAGE_QUALITY",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
    "AIOS_IMAGE_AZURE_DEPLOYMENT",
    "GEMINI_API_KEY",
    "AIOS_IMAGE_GEMINI_MODEL",
)


@pytest.fixture(autouse=True)
def _no_environment(monkeypatch) -> None:
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)


async def test_nothing_set_means_openai_unavailable_and_medium(tmp_path) -> None:
    async with Console(tmp_path) as c:
        state = await (
            await c.client.get("/api/settings/images", headers=c.headers(ALICE, write=True))
        ).json()
        assert state["provider"] == "openai" and state["quality"] == "medium"
        assert not state["available"]
        check = await c.client.post(
            "/api/settings/images/check", headers=c.headers(ALICE, write=True)
        )
        assert (await check.json()) == {"ok": False, "detail": "no OpenAI key is set"}


async def test_the_key_is_a_secret_shared_with_voice_and_the_check_draws(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        response = await c.client.put(
            "/api/settings/images",
            json={"values": {"OPENAI_API_KEY": " sk-x ", "AIOS_IMAGE_QUALITY": "low"}},
            headers=admin,
        )
        state = await response.json()
        fields = {f["variable"]: f for f in state["fields"]}
        assert fields["OPENAI_API_KEY"]["source"] == "variable"
        assert fields["OPENAI_API_KEY"]["value"] is None
        assert state["quality"] == "low"
        stored = c.variables.get("OPENAI_API_KEY")
        assert stored is not None and stored.secret
        voice = await (await c.client.get("/api/settings/voice", headers=admin)).json()
        assert {f["variable"]: f for f in voice["fields"]}["OPENAI_API_KEY"]["source"] == "variable"

        c.openai_images.available = True
        check = await (await c.client.post("/api/settings/images/check", headers=admin)).json()
        assert check["ok"] and check["detail"].startswith("works")
        [request] = c.openai_images.requests
        assert request.quality == "low" and request.source is None

        c.openai_images.error = "the image service said 401: bad key"
        check = await (await c.client.post("/api/settings/images/check", headers=admin)).json()
        assert check == {"ok": False, "detail": "the image service said 401: bad key"}


async def test_azure_once_complete_and_choices_are_checked(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        for values in (
            {"AIOS_IMAGE_PROVIDER": "local"},
            {"AIOS_IMAGE_QUALITY": "ultra"},
            {"SOMETHING_ELSE": "x"},
        ):
            response = await c.client.put(
                "/api/settings/images", json={"values": values}, headers=admin
            )
            assert response.status == 400
        response = await c.client.put(
            "/api/settings/images",
            json={
                "values": {
                    "AZURE_OPENAI_ENDPOINT": "https://r.openai.azure.com/",
                    "AZURE_OPENAI_API_KEY": "k",
                    "AIOS_IMAGE_AZURE_DEPLOYMENT": "gpt-image-2.6-flare",
                }
            },
            headers=admin,
        )
        state = await response.json()
        # No OpenAI key, a complete Azure OpenAI setting: Azure.
        assert state["provider"] == "azure" and state["available"]


async def test_a_gemini_key_alone_means_gemini(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        response = await c.client.put(
            "/api/settings/images", json={"values": {"GEMINI_API_KEY": "g"}}, headers=admin
        )
        state = await response.json()
        assert state["provider"] == "gemini" and state["available"]
        fields = {f["variable"]: f for f in state["fields"]}
        assert fields["GEMINI_API_KEY"]["secret"] and fields["GEMINI_API_KEY"]["value"] is None
        stored = c.variables.get("GEMINI_API_KEY")
        assert stored is not None and stored.secret


async def test_only_administrators(tmp_path) -> None:
    async with Console(tmp_path) as c:
        response = await c.client.get("/api/settings/images", headers=c.headers(BOB))
        assert response.status == 403
