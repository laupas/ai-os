from collections.abc import Callable

from aios.config.budgets_config import BudgetsConfig
from aios.imaging.image_provider import ImageProvider
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_shape import ImageShape

# USD for one square picture, from the providers' price lists (December 2026);
# `budgets.image_prices` in aios.yaml replaces them per provider.
PRICES: dict[str, dict[str, float]] = {
    ImageProvider.OPENAI: {"low": 0.011, "medium": 0.042, "high": 0.167},
    ImageProvider.AZURE: {"low": 0.011, "medium": 0.042, "high": 0.167},
    ImageProvider.GEMINI: {"low": 0.039, "medium": 0.039, "high": 0.134},
    ImageProvider.LOCAL: {"low": 0.0, "medium": 0.0, "high": 0.0},
}
# OpenAI's image models charge for pixels: a portrait or landscape picture has half
# as many again as a square one.
WIDE = 1.5
BY_PIXEL = {ImageProvider.OPENAI, ImageProvider.AZURE}


class ImagePriceList:
    """What a picture will cost, estimated before it is drawn so a budget can refuse
    it, and charged when it is: by provider, quality and shape. The local model is
    free."""

    def __init__(self, config: Callable[[], BudgetsConfig] = BudgetsConfig) -> None:
        self._config = config

    def price(self, provider: ImageProvider, request: ImageRequest) -> float:
        prices = self._config().image_prices.get(provider.value) or PRICES[provider]
        quality = request.quality.value
        square = prices.get(quality, PRICES[provider][quality])
        wide = request.shape is not ImageShape.SQUARE and provider in BY_PIXEL
        return round(square * WIDE if wide else square, 6)
