from __future__ import annotations

import base64
import binascii
import os

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from ...errors import IntegrationConfigurationError

_ENVELOPE_VERSION = "v1"
_NONCE_BYTES = 12
_KEY_BYTES = 32
_AAD = b"jarvis:daymark:credential:v1"


class CredentialDecryptionError(Exception):
    """Raised when a stored credential envelope is malformed or fails authentication."""


class CredentialCipher:
    """Authenticated encryption (AES-256-GCM) for integration credentials at rest.

    Stored format: ``v1.<base64url nonce>.<base64url ciphertext+tag>``.
    A fresh 96-bit nonce is generated for every encryption. The envelope version
    is authenticated as additional data, and no plaintext fallback exists.
    """

    def __init__(self, key: bytes) -> None:
        if not isinstance(key, bytes) or len(key) != _KEY_BYTES:
            raise IntegrationConfigurationError(
                "DAYMARK credential encryption key is invalid."
            )
        self._aead = AESGCM(key)

    @staticmethod
    def generate_key() -> str:
        """Return a new base64url-encoded 256-bit key (for operator setup/tests)."""
        return _b64encode(os.urandom(_KEY_BYTES))

    @classmethod
    def from_encoded_key(cls, encoded_key: str) -> CredentialCipher:
        if not encoded_key or not encoded_key.strip():
            raise IntegrationConfigurationError(
                "DAYMARK credential encryption is not configured."
            )
        try:
            key = _b64decode(encoded_key.strip())
        except (ValueError, binascii.Error) as exc:
            raise IntegrationConfigurationError(
                "DAYMARK credential encryption key is invalid."
            ) from exc
        if len(key) != _KEY_BYTES:
            raise IntegrationConfigurationError(
                "DAYMARK credential encryption key must encode 32 bytes."
            )
        return cls(key)

    def encrypt(self, plaintext: str) -> str:
        nonce = os.urandom(_NONCE_BYTES)
        ciphertext = self._aead.encrypt(nonce, plaintext.encode("utf-8"), _AAD)
        return f"{_ENVELOPE_VERSION}.{_b64encode(nonce)}.{_b64encode(ciphertext)}"

    def decrypt(self, envelope: str) -> str:
        if not isinstance(envelope, str):
            raise CredentialDecryptionError("Stored credential is malformed.")
        parts = envelope.split(".")
        if len(parts) != 3 or parts[0] != _ENVELOPE_VERSION:
            raise CredentialDecryptionError("Stored credential is malformed.")
        try:
            nonce = _b64decode(parts[1])
            ciphertext = _b64decode(parts[2])
        except (ValueError, binascii.Error) as exc:
            raise CredentialDecryptionError("Stored credential is malformed.") from exc
        if len(nonce) != _NONCE_BYTES or len(ciphertext) < 16:
            raise CredentialDecryptionError("Stored credential is malformed.")
        try:
            plaintext = self._aead.decrypt(nonce, ciphertext, _AAD)
            return plaintext.decode("utf-8")
        except (InvalidTag, UnicodeDecodeError, ValueError) as exc:
            raise CredentialDecryptionError(
                "Stored credential failed authentication."
            ) from exc


def _b64encode(value: bytes) -> str:
    return base64.urlsafe_b64encode(value).rstrip(b"=").decode("ascii")


def _b64decode(value: str) -> bytes:
    if not value or any(ch.isspace() for ch in value):
        raise ValueError("Invalid base64 value.")
    padded = value + "=" * (-len(value) % 4)
    return base64.b64decode(padded.encode("ascii"), altchars=b"-_", validate=True)
