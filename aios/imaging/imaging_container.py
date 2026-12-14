from dependency_injector import containers, providers

from aios.imaging.azure_openai_image_generator import AzureOpenAiImageGenerator
from aios.imaging.gemini_image_generator import GeminiImageGenerator
from aios.imaging.image_provider import ImageProvider
from aios.imaging.image_settings import ImageSettings
from aios.imaging.local_image_generator import LocalImageGenerator
from aios.imaging.local_image_models import LocalImageModels
from aios.imaging.openai_image_generator import OpenAiImageGenerator
from aios.imaging.selected_image_generator import SelectedImageGenerator


class ImagingContainer(containers.DeclarativeContainer):
    resolver = providers.Dependency()
    data_dir = providers.Dependency()

    settings = providers.Singleton(ImageSettings, resolver=resolver)
    local_models = providers.Singleton(
        LocalImageModels,
        directory=providers.Callable(lambda d: d / "models" / "images", data_dir),
    )
    local = providers.Singleton(LocalImageGenerator, settings=settings, models=local_models)
    generator = providers.Singleton(
        SelectedImageGenerator,
        settings=settings,
        by_provider=providers.Dict(
            {
                ImageProvider.LOCAL.value: local,
                ImageProvider.OPENAI.value: providers.Singleton(
                    OpenAiImageGenerator, settings=settings
                ),
                ImageProvider.AZURE.value: providers.Singleton(
                    AzureOpenAiImageGenerator, settings=settings
                ),
                ImageProvider.GEMINI.value: providers.Singleton(
                    GeminiImageGenerator, settings=settings
                ),
            }
        ),
    )
