from typing import Annotated

from pydantic import Field

from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.storage_source import StorageSource

KnowledgeSource = Annotated[StorageSource | PathSource, Field(discriminator="type")]
"""Where a collection's documents come from, told apart by `type`."""
