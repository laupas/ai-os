from dependency_injector import containers, providers

from aios.synthesis.azure_openai_synthesizer import AzureOpenAiSynthesizer
from aios.synthesis.openai_synthesizer import OpenAiSynthesizer
from aios.synthesis.selected_synthesizer import SelectedSynthesizer
from aios.synthesis.speech_settings import SpeechSettings


class SynthesisContainer(containers.DeclarativeContainer):
    resolver = providers.Dependency()
    transcription_settings = providers.Dependency()

    settings = providers.Singleton(
        SpeechSettings, resolver=resolver, transcription=transcription_settings
    )
    synthesizer = providers.Singleton(
        SelectedSynthesizer,
        settings=settings,
        openai=providers.Singleton(OpenAiSynthesizer, settings=settings),
        azure=providers.Singleton(AzureOpenAiSynthesizer, settings=settings),
    )
