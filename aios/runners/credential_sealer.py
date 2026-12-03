import base64
import json
import os

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey, X25519PublicKey
from cryptography.hazmat.primitives.ciphers.aead import ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

INFO = b"aios-runner-credentials-v1"


class CredentialSealer:
    """Seals the Claude credentials for one runner, on top of TLS: only the holder
    of the runner's private key opens them, and a run's sealed box is no use to
    any other runner.

    An ephemeral X25519 key agrees a secret with the runner's key; HKDF-SHA256
    (salted with both public keys) makes the ChaCha20-Poly1305 key. The box is
    base64 of: ephemeral public key (32) | nonce (12) | ciphertext. The runner's
    `CredentialOpener` is the other half; keep the two in step.
    """

    @staticmethod
    def seal(public_key: str, values: dict[str, str]) -> str:
        recipient = X25519PublicKey.from_public_bytes(base64.b64decode(public_key))
        ephemeral = X25519PrivateKey.generate()
        ephemeral_public = ephemeral.public_key().public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        recipient_bytes = recipient.public_bytes(
            serialization.Encoding.Raw, serialization.PublicFormat.Raw
        )
        key = HKDF(
            algorithm=hashes.SHA256(),
            length=32,
            salt=ephemeral_public + recipient_bytes,
            info=INFO,
        ).derive(ephemeral.exchange(recipient))
        nonce = os.urandom(12)
        sealed = ChaCha20Poly1305(key).encrypt(nonce, json.dumps(values).encode(), INFO)
        return base64.b64encode(ephemeral_public + nonce + sealed).decode()

    @staticmethod
    def valid_key(public_key: str) -> bool:
        try:
            X25519PublicKey.from_public_bytes(base64.b64decode(public_key, validate=True))
        except ValueError:
            return False
        return True
