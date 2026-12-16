from typing import Annotated

from pydantic import Field

from aios.entities.knowledge.path_source import PathSource
from aios.entities.knowledge.space_source import SpaceSource

KnowledgeSource = Annotated[SpaceSource | PathSource, Field(discriminator="type")]
"""Where a collection's documents come from, told apart by `type`."""
