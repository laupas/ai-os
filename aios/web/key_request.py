from typing import Literal

from pydantic import BaseModel


class KeyRequest(BaseModel):
    """Which kind of SSH key to generate: Ed25519, or RSA for servers that take only
    RSA (Azure DevOps)."""

    kind: Literal["ed25519", "rsa"] = "ed25519"
