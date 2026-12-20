from __future__ import annotations

import base64

import pytest

from app.errors import IntegrationConfigurationError
from app.integrations.credentials.crypto import CredentialCipher, CredentialDecryptionError

TEST_CREDENTIAL = (
    "dmi_" + base64.urlsafe_b64encode(bytes(range(32))).rstrip(b"=").decode("ascii")
)


def _cipher(seed: bytes = b"k" * 32) -> CredentialCipher:
    return CredentialCipher(seed)


def test_encrypt_decrypt_round_trip_and_no_plaintext_in_envelope():
    cipher = _cipher()
    envelope = cipher.encrypt(TEST_CREDENTIAL)
    assert envelope.startswith("v1.")
    assert TEST_CREDENTIAL not in envelope
    assert cipher.decrypt(envelope) == TEST_CREDENTIAL


def test_repeated_encryptions_use_fresh_nonces():
    cipher = _cipher()
    first = cipher.encrypt(TEST_CREDENTIAL)
    second = cipher.encrypt(TEST_CREDENTIAL)
    assert first != second
    first_nonce = first.split(".")[1]
    second_nonce = second.split(".")[1]
    assert first_nonce != second_nonce
    assert cipher.decrypt(first) == TEST_CREDENTIAL
    assert cipher.decrypt(second) == TEST_CREDENTIAL


def test_tampered_ciphertext_and_nonce_are_rejected():
    cipher = _cipher()
    envelope = cipher.encrypt(TEST_CREDENTIAL)
    version, nonce, ciphertext = envelope.split(".")
    tampered_ciphertext = ciphertext[:-1] + ("A" if ciphertext[-1] != "A" else "B")
    with pytest.raises(CredentialDecryptionError):
        cipher.decrypt(f"{version}.{nonce}.{tampered_ciphertext}")
    tampered_nonce = nonce[:-1] + ("A" if nonce[-1] != "A" else "B")
    with pytest.raises(CredentialDecryptionError):
        cipher.decrypt(f"{version}.{tampered_nonce}.{ciphertext}")


def test_wrong_key_and_unsupported_version_are_rejected():
    envelope = _cipher(b"a" * 32).encrypt(TEST_CREDENTIAL)
    with pytest.raises(CredentialDecryptionError):
        _cipher(b"b" * 32).decrypt(envelope)
    version, nonce, ciphertext = envelope.split(".")
    with pytest.raises(CredentialDecryptionError):
        _cipher().decrypt(f"v2.{nonce}.{ciphertext}")
    with pytest.raises(CredentialDecryptionError):
        _cipher().decrypt(f"{version}.{nonce}.{ciphertext}.extra")


def test_malformed_and_empty_envelopes_are_rejected():
    cipher = _cipher()
    for malformed in ("", "v1", "v1..", "v1.!!!.???", "v1.AAAA.AAAA", None):
        with pytest.raises(CredentialDecryptionError):
            cipher.decrypt(malformed)  # type: ignore[arg-type]


def test_missing_or_invalid_key_fails_closed():
    with pytest.raises(IntegrationConfigurationError) as missing:
        CredentialCipher.from_encoded_key("")
    assert missing.value.code == "integration_configuration_error"
    assert missing.value.status_code == 503
    with pytest.raises(IntegrationConfigurationError):
        CredentialCipher.from_encoded_key("   ")
    with pytest.raises(IntegrationConfigurationError):
        CredentialCipher.from_encoded_key("not-base64!!")
    short_key = base64.urlsafe_b64encode(b"x" * 31).decode("ascii")
    with pytest.raises(IntegrationConfigurationError):
        CredentialCipher.from_encoded_key(short_key)
    with pytest.raises(IntegrationConfigurationError):
        CredentialCipher(b"too-short")


def test_generated_key_is_256_bit_base64url_and_round_trips():
    first = CredentialCipher.generate_key()
    second = CredentialCipher.generate_key()
    assert first != second
    assert len(first) == 43
    assert len(base64.urlsafe_b64decode(first + "=")) == 32
    cipher = CredentialCipher.from_encoded_key(first)
    assert cipher.decrypt(cipher.encrypt(TEST_CREDENTIAL)) == TEST_CREDENTIAL
