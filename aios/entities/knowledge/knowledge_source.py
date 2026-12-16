from typing import Annotated

from pydantic import Field

from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.upload_source import UploadSource

KnowledgeSource = Annotated[UploadSource | PathSource, Field(discriminator="type")]
"""Where a collection's documents come from, told apart by `type`."""
