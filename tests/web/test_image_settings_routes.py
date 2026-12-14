import pytest

from tests.web.console import ALICE, BOB, Console

KEYS = (
    "OPENAI_API_KEY",
    "AIOS_IMAGE_PROVIDER",
    "AIOS_IMAGE_QUALITY",
    "AIOS_IMAGE_LOCAL_MODEL",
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


async def test_nothing_set_means_local_off_until_the_model_is_downloaded(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        state = await (await c.client.get("/api/settings/images", headers=admin)).json()
        assert state["provider"] == "local" and state["quality"] == "medium"
        assert state["local_model"] == "sd-turbo" and state["local_engine"]
        assert not state["available"]
        names = [m["name"] for m in state["models"]]
        assert names == ["sd-turbo", "sdxl-turbo", "sd15-lcm"]
        assert all(m["state"] == "missing" and m["licence"] for m in state["models"])
        check = await (await c.client.post("/api/settings/images/check", headers=admin)).json()
        assert check == {"ok": False, "detail": "the local model is not downloaded"}

        response = await c.client.post("/api/settings/images/models/sd15-lcm", headers=admin)
        assert response.status == 200
        await c.image_models.wait("sd15-lcm")
        model_dir = tmp_path / "models" / "images" / "sd15-lcm"
        assert (model_dir / "model.safetensors").is_file()
        assert (model_dir / "lora" / "lcm.safetensors").is_file()
        assert (model_dir / "taesd.safetensors").is_file()
        await c.client.put(
            "/api/settings/images",
            json={"values": {"AIOS_IMAGE_LOCAL_MODEL": "sd15-lcm"}},
            headers=admin,
        )
        state = await (await c.client.get("/api/settings/images", headers=admin)).json()
        assert state["available"]
        check = await (await c.client.post("/api/settings/images/check", headers=admin)).json()
        assert check["ok"]
        [(model, request)] = c.diffusion.drawn
        assert model == "sd15-lcm" and request.quality == "low"

        response = await c.client.delete("/api/settings/images/models/sd15-lcm", headers=admin)
        state = await response.json()
        assert not model_dir.exists() and not state["available"]


async def test_without_the_engine_the_local_option_says_so(tmp_path) -> None:
    async with Console(tmp_path) as c:
        c.diffusion.installed = False
        admin = c.headers(ALICE, write=True)
        state = await (await c.client.get("/api/settings/images", headers=admin)).json()
        assert not state["local_engine"]
        check = await (await c.client.post("/api/settings/images/check", headers=admin)).json()
        assert check == {"ok": False, "detail": "this ai-os image has no local image engine"}


async def test_an_unknown_local_model_is_refused(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        response = await c.client.put(
            "/api/settings/images",
            json={"values": {"AIOS_IMAGE_LOCAL_MODEL": "flux"}},
            headers=admin,
        )
        assert response.status == 400
        response = await c.client.post("/api/settings/images/models/flux", headers=admin)
        assert response.status == 404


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
            {"AIOS_IMAGE_PROVIDER": "stable-diffusion"},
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
