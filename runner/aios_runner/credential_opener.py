import base64
import json

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

INFO = b"aios-runner-credentials-v1"


class CredentialOpener:
    """Opens what ai-os sealed to this runner's key (ai-os's `CredentialSealer`;
    keep the two in step): base64 of ephemeral public key | nonce | ciphertext."""

    def __init__(self, private_key: str) -> None:
        self._key = X25519PrivateKey.from_private_bytes(base64.b64decode(private_key))

    @staticmethod
    def new_key() -> tuple[str, str]:
        """A new key pair: (private, public), both base64."""
        key = X25519PrivateKey.generate()
        private = key.private_bytes(
            serialization.Encoding.Raw,
            serialization.PrivateFormat.Raw,
            serialization.NoEncryption(),
        )
        public = key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        return base64.b64encode(private).decode(), base64.b64encode(public).decode()

    def open(self, sealed: str) -> dict[str, str]:
        data = base64.b64decode(sealed)
        ephemeral_public, nonce, ciphertext = data[:32], data[32:44], data[44:]
        own_public = self._key.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        shared = self._key.exchange(X25519PublicKey.from_public_bytes(ephemeral_public))
        key = HKDF(
            algorithm=hashes.SHA256(), length=32, salt=ephemeral_public + own_public, info=INFO
        ).derive(shared)
        values = json.loads(ChaCha20Poly1305(key).decrypt(nonce, ciphertext, INFO))
        return {str(k): str(v) for k, v in values.items()}
