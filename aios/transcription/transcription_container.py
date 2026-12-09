from dependency_injector import containers, providers

from aios.transcription.azure_openai_transcriber import AzureOpenAiTranscriber
from aios.transcription.local_models import LocalModels
from aios.transcription.local_transcriber import LocalTranscriber
from aios.transcription.openai_transcriber import OpenAiTranscriber
from aios.transcription.selected_transcriber import SelectedTranscriber
from aios.transcription.transcription_settings import TranscriptionSettings


class TranscriptionContainer(containers.DeclarativeContainer):
    resolver = providers.Dependency()
    data_dir = providers.Dependency()

    settings = providers.Singleton(TranscriptionSettings, resolver=resolver)
    local_models = providers.Singleton(
        LocalModels,
        directory=providers.Callable(lambda d: d / "models" / "whisper", data_dir),
    )
    local = providers.Singleton(LocalTranscriber, settings=settings, models=local_models)
    transcriber = providers.Singleton(
        SelectedTranscriber,
        settings=settings,
        local=local,
        openai=providers.Singleton(OpenAiTranscriber, settings=settings),
        azure=providers.Singleton(AzureOpenAiTranscriber, settings=settings),
    )
