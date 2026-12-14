from pydantic import BaseModel

from aios.entities.users.language import Language


class LanguageRequest(BaseModel):
    """The caller's own language; None goes back to the installation's."""

    language: Language | None
