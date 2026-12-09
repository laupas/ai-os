import pytest

from aios.transcription.openai_transcriber import OpenAiTranscriber
from aios.transcription.transcription_provider import TranscriptionProvider
from aios.transcription.transcription_settings import TranscriptionSettings
from tests.web.console import ALICE, BOB, Console

KEYS = (
    "OPENAI_API_KEY",
    "AIOS_TRANSCRIBE_PROVIDER",
    "AZURE_OPENAI_ENDPOINT",
    "AZURE_OPENAI_API_KEY",
)


@pytest.fixture(autouse=True)
def _no_environment(monkeypatch) -> None:
    for name in KEYS:
        monkeypatch.delenv(name, raising=False)


async def test_the_key_is_a_secret_variable_the_transcriber_reads_at_once(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("AIOS_TRANSCRIBE_LANGUAGE", "de")
    async with Console(tmp_path) as c:
        transcriber = OpenAiTranscriber(TranscriptionSettings(c.variable_resolver))
        assert not transcriber.is_available()
        response = await c.client.put(
            "/api/settings/voice",
            json={"values": {"OPENAI_API_KEY": " sk-x ", "AIOS_TRANSCRIBE_LANGUAGE": ""}},
            headers=c.headers(ALICE, write=True),
        )
        state = await response.json()
        fields = {f["variable"]: f for f in state["fields"]}
        assert fields["OPENAI_API_KEY"] == {
            "variable": "OPENAI_API_KEY",
            "secret": True,
            "source": "variable",
            "value": None,
        }
        assert fields["AIOS_TRANSCRIBE_LANGUAGE"]["source"] == "environment"
        assert fields["AIOS_TRANSCRIBE_LANGUAGE"]["value"] == "de"
        assert transcriber.is_available()
        # An OpenAI key and no choice made: OpenAI, as before there was a choice.
        assert state["provider"] == "openai"
        stored = c.variables.get("OPENAI_API_KEY")
        assert stored is not None and stored.secret


async def test_local_by_default_off_until_the_model_is_downloaded_then_it_transcribes(
    tmp_path,
) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        state = await (await c.client.get("/api/settings/voice", headers=admin)).json()
        assert state["provider"] == "local" and state["local_model"] == "small"
        assert not state["available"]
        small = next(m for m in state["models"] if m["name"] == "small")
        assert small["state"] == "missing"
        check = await (await c.client.post("/api/settings/voice/check", headers=admin)).json()
        assert check == {"ok": False, "detail": "the local model is not downloaded"}

        response = await c.client.post("/api/settings/voice/models/small", headers=admin)
        assert response.status == 200
        await c.voice_models.wait("small")
        state = await (await c.client.get("/api/settings/voice", headers=admin)).json()
        small = next(m for m in state["models"] if m["name"] == "small")
        assert small["state"] == "ready" and state["available"]
        assert (tmp_path / "models" / "whisper" / "small" / "model.bin").is_file()

        check = await (await c.client.post("/api/settings/voice/check", headers=admin)).json()
        assert check["ok"] and check["detail"].startswith("works")
        assert await c.voice_transcriber.transcribe(b"audio", "a.webm") == "local words"
        assert len(c.whisper.loaded) == 1  # loaded once, kept

        deleted = await c.client.delete("/api/settings/voice/models/small", headers=admin)
        state = await deleted.json()
        assert not state["available"]
        assert not (tmp_path / "models" / "whisper" / "small").exists()


async def test_a_failed_download_is_shown_and_leaves_nothing_behind(tmp_path) -> None:
    async with Console(tmp_path) as c:

        def broken(repo, target) -> None:
            (target / "half").write_text("x")
            raise OSError("network down")

        c.voice_models._fetch = broken
        admin = c.headers(ALICE, write=True)
        await c.client.post("/api/settings/voice/models/base", headers=admin)
        await c.voice_models.wait("base")
        state = c.voice_models.state("base")
        assert state.state == "failed" and state.error == "network down"
        assert not (tmp_path / "models" / "whisper" / "base").exists()
        unknown = await c.client.post("/api/settings/voice/models/huge", headers=admin)
        assert unknown.status == 404


async def test_the_service_and_model_are_chosen_and_checked(tmp_path) -> None:
    async with Console(tmp_path) as c:
        admin = c.headers(ALICE, write=True)
        bad = await c.client.put(
            "/api/settings/voice",
            json={"values": {"AIOS_TRANSCRIBE_PROVIDER": "siri"}},
            headers=admin,
        )
        assert bad.status == 400
        bad = await c.client.put(
            "/api/settings/voice",
            json={"values": {"AIOS_TRANSCRIBE_LOCAL_MODEL": "huge"}},
            headers=admin,
        )
        assert bad.status == 400
        response = await c.client.put(
            "/api/settings/voice",
            json={
                "values": {
                    "AIOS_TRANSCRIBE_PROVIDER": "azure",
                    "AZURE_OPENAI_ENDPOINT": "https://x.openai.azure.com/",
                    "AZURE_OPENAI_API_KEY": "k",
                }
            },
            headers=admin,
        )
        state = await response.json()
        assert state["provider"] == "azure" and not state["available"]
        assert c.voice_settings.azure_endpoint() == "https://x.openai.azure.com"
        assert c.voice_settings.provider() is TranscriptionProvider.AZURE
        check = await (await c.client.post("/api/settings/voice/check", headers=admin)).json()
        assert check == {"ok": False, "detail": "endpoint, key and deployment are not all set"}


async def test_voice_settings_are_for_administrators(tmp_path) -> None:
    async with Console(tmp_path) as c:
        bob = c.headers(BOB, write=True)
        assert (
            await c.client.put("/api/settings/voice", json={"values": {}}, headers=bob)
        ).status == 403
        assert (await c.client.post("/api/settings/voice/models/small", headers=bob)).status == 403
        assert (
            await c.client.delete("/api/settings/voice/models/small", headers=bob)
        ).status == 403
