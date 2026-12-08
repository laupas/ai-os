from typing import Annotated

from pydantic import StringConstraints

EVERYONE = "everyone"
"""The built-in group everybody is in."""

AudienceEntry = Annotated[
    str, StringConstraints(pattern=r"^(everyone|(group|team):[A-Za-z0-9_.-]+)$")
]
"""Who an agent or connector is available to: `everyone`, `group:<id>` or
`team:<id>`. Administrators always are."""
