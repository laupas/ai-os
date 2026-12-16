import base64
from typing import Any

from aios.conversations.artifact_publisher import ArtifactPublisher
from aios.conversations.conversation_file_error import ConversationFileError
from aios.conversations.conversation_files import ConversationFiles
from aios.entities.artifacts.artifact_format import ArtifactFormat
from aios.imaging.image_generation_error import ImageGenerationError
from aios.imaging.image_generator import ImageGenerator
from aios.imaging.image_price_list import ImagePriceList
from aios.imaging.image_quality import ImageQuality
from aios.imaging.image_request import ImageRequest
from aios.imaging.image_settings import ImageSettings
from aios.imaging.image_shape import ImageShape
from aios.tools.ai_image_mark import AiImageMark
from aios.tools.aios_tool import AiosTool
from aios.tools.service_spend_check import ServiceSpendCheck
from aios.tools.tool_context import ToolContext
from aios.tools.tool_error import ToolError
from aios.usage.service_charges import ServiceCharges

IMAGES = "images"
"""The service a picture is charged under in a turn's usage."""
MAX_TITLE = 200
MAX_PROMPT = 8_000
NOT_SET_UP = (
    "Making pictures is not set up here: an administrator chooses a service and its "
    "key in Settings → Images."
)


class CreateImageTool(AiosTool):
    """Draws a picture with the image service Settings → Images chose, or changes
    one of the conversation's pictures, and shows it in the conversation like an
    artifact (`ArtifactPublisher`), marked as AI-generated (`AiImageMark`).

    A picture is priced before it is drawn (`ImagePriceList`): refused when the
    user's budget does not cover it (`ServiceSpendCheck`), and charged to the turn
    when drawn (`ServiceCharges`), so it counts in the usage and the budgets."""

    NAME = "create_image"

    def __init__(
        self,
        generator: ImageGenerator,
        settings: ImageSettings,
        files: ConversationFiles,
        publisher: ArtifactPublisher,
        mark: AiImageMark,
        prices: ImagePriceList | None = None,
        charges: ServiceCharges | None = None,
        spend: ServiceSpendCheck | None = None,
    ) -> None:
        self._prices = prices or ImagePriceList()
        self._charges = charges
        self._spend = spend
        self._generator = generator
        self._settings = settings
        self._files = files
        self._publisher = publisher
        self._mark = mark

    @property
    def name(self) -> str:
        return self.NAME

    @property
    def description(self) -> str:
        return (
            "Create a picture from a description: an image model draws it, and the user "
            "sees it in this conversation (inline in the web console, as a file on "
            "Slack, as a link elsewhere). Describe subject, style, composition, colours "
            "and any text to show in it, in English for best results. To change a "
            "picture instead (one the user sent, or one made here), pass its reference "
            "as `source`. The result has a reference aios:artifact/<id> that you can "
            "hand to a connector tool, e.g. to post it. Every picture costs money and "
            "takes up to a minute: make one, unless asked for more. Not for charts or "
            "diagrams with exact data: draw those as SVG in create_artifact."
        )

    @property
    def input_schema(self) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "prompt": {"type": "string", "description": "What to draw, or to change"},
                "title": {"type": "string", "description": "Short title, also the file name"},
                "shape": {
                    "type": "string",
                    "enum": [s.value for s in ImageShape],
                    "description": "square (default), portrait or landscape",
                },
                "quality": {
                    "type": "string",
                    "enum": [q.value for q in ImageQuality],
                    "description": "low for a quick draft; high only when asked for, it "
                    "is slow and dear. Leave out for the configured default.",
                },
                "source": {
                    "type": "string",
                    "description": "aios:image/<id> or aios:artifact/<id> of a picture "
                    "of this conversation, to change it",
                },
            },
            "required": ["prompt"],
        }

    async def run(self, args: dict[str, Any], context: ToolContext) -> str:
        prompt = str(args.get("prompt") or "").strip()
        if not prompt:
            raise ToolError("Say what to draw in prompt.")
        if len(prompt) > MAX_PROMPT:
            raise ToolError(f"The prompt is longer than {MAX_PROMPT} characters.")
        title = str(args.get("title") or "").strip() or self._title_from(prompt)
        if len(title) > MAX_TITLE:
            raise ToolError(f"The title must have at most {MAX_TITLE} characters.")
        request = ImageRequest(
            prompt=prompt,
            shape=self._choice(ImageShape, args.get("shape"), ImageShape.SQUARE, "shape"),
            quality=self._choice(
                ImageQuality, args.get("quality"), self._settings.quality(), "quality"
            ),
        )
        source = str(args.get("source") or "").strip()
        if source:
            try:
                request.source_type, request.source = await self._files.picture(
                    context.conversation_id, source
                )
            except ConversationFileError as exc:
                raise ToolError(str(exc)) from exc
        if not self._generator.is_available():
            raise ToolError(NOT_SET_UP)
        price = self._prices.price(self._settings.provider(), request)
        if self._spend is not None and price > 0:
            refusal = await self._spend.refusal(context.user, price)
            if refusal is not None:
                raise ToolError(refusal)
        try:
            image = await self._generator.generate(request)
        except ImageGenerationError as exc:
            raise ToolError(f"No picture: {exc}") from exc
        if self._charges is not None:
            self._charges.add(context.conversation_id, IMAGES, price)
        artifact = await self._publisher.publish(
            context.conversation_id,
            context.user,
            context.binding,
            title,
            ArtifactFormat.PNG,
            base64.b64encode(self._mark.mark(image.data)).decode(),
        )
        ref = ConversationFiles.artifact_ref(artifact.id)
        return f"Created the picture {title!r} ({ref}); the user sees it in the conversation."

    @staticmethod
    def _choice(kind: Any, value: Any, default: Any, name: str) -> Any:
        if value is None or value == "":
            return default
        try:
            return kind(str(value).strip().lower())
        except ValueError as exc:
            choices = ", ".join(k.value for k in kind)
            raise ToolError(f"{name} must be one of {choices}.") from exc

    @staticmethod
    def _title_from(prompt: str) -> str:
        words = prompt.split()
        title = " ".join(words[:8])
        return title if len(words) <= 8 else f"{title} …"
