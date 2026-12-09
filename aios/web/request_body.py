from aiohttp import web
from pydantic import BaseModel, ValidationError


class RequestBody:
    """Reads a JSON request body into a model, answering 400 when it does not fit."""

    @staticmethod
    async def parse[M: BaseModel](
        request: web.Request, model: type[M], max_bytes: int | None = None
    ) -> M:
        """`max_bytes` lets a route take more than the server's 1 MB (images in a
        chat message); the body is read in chunks up to it."""
        try:
            if max_bytes is None:
                return model.model_validate(await request.json())
            return model.model_validate_json(await RequestBody._read(request, max_bytes))
        except (ValueError, ValidationError) as exc:
            raise web.HTTPBadRequest(text=str(exc)) from exc

    @staticmethod
    async def _read(request: web.Request, max_bytes: int) -> bytes:
        body = bytearray()
        async for chunk in request.content.iter_chunked(64 * 1024):
            body += chunk
            if len(body) > max_bytes:
                raise web.HTTPRequestEntityTooLarge(max_size=max_bytes, actual_size=len(body))
        return bytes(body)
