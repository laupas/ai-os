from datetime import datetime

from pydantic import BaseModel, Field

from aios.backup.backup_part import BackupPart


class BackupHeader(BaseModel):
    """The readable start of a backup file: what it is and which key opens it. The
    rest is encrypted, and this header is bound to it, so it cannot be altered."""

    format: int = 1
    created_at: datetime
    aios_version: str
    key_fingerprint: str
    """The secrets key the backup was made with (`SecretBox.fingerprint`): a restore
    needs that key, as AIOS_SECRETS_KEY or AIOS_SECRETS_KEY_PREVIOUS."""
    left_out: list[str]
    """What the backup does not hold, relative to the data dir."""
    parts: list[BackupPart] = Field(default_factory=BackupPart.all)
    """The folders it holds; a backup made before this choice existed holds all three."""
