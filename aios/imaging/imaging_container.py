from dependency_injector import containers, providers

from aios.imaging.azure_openai_image_generator import AzureOpenAiImageGenerator
from aios.imaging.gemini_image_generator import GeminiImageGenerator
from aios.imaging.image_provider import ImageProvider
from aios.imaging.image_settings import ImageSettings
from aios.imaging.openai_image_generator import OpenAiImageGenerator
from aios.imaging.selected_image_generator import SelectedImageGenerator


class ImagingContainer(containers.DeclarativeContainer):
    resolver = providers.Dependency()

    settings = providers.Singleton(ImageSettings, resolver=resolver)
    generator = providers.Singleton(
        SelectedImageGenerator,
        settings=settings,
        by_provider=providers.Dict(
            {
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
