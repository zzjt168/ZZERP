"""Tenant secret encryption — master key only from environment.

Backends:
- fernet  (default): Fernet (AES-CBC + HMAC)
- aesgcm: AES-256-GCM (nonce || ciphertext || tag)

Plaintext MUST NOT be written to disk; only ciphertext belongs in zz.tenant_secret.
"""

from __future__ import annotations

import os
from base64 import urlsafe_b64encode
from enum import Enum
from hashlib import sha256

from cryptography.fernet import Fernet, InvalidToken
from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class CryptoBackend(str, Enum):
    FERNET = "fernet"
    AESGCM = "aesgcm"


class MasterKeyError(RuntimeError):
    """Raised when ZZ_MASTER_KEY is missing or unusable."""


class DecryptionError(RuntimeError):
    """Raised when ciphertext cannot be decrypted."""


def _require_master_key(explicit: str | None = None) -> str:
    key = explicit if explicit is not None else os.environ.get("ZZ_MASTER_KEY", "")
    key = (key or "").strip()
    if not key:
        raise MasterKeyError("ZZ_MASTER_KEY is required and must not be empty")
    return key


def derive_fernet_key(master_key: str) -> bytes:
    """Derive a Fernet key from an arbitrary master secret (hex/passphrase/urlsafe)."""
    # If already a valid Fernet key (32 url-safe-base64 bytes → 44 chars), reuse.
    raw = master_key.encode("utf-8")
    if len(master_key) == 44:
        try:
            Fernet(master_key.encode("ascii"))
            return master_key.encode("ascii")
        except (ValueError, InvalidToken, Exception):
            pass
    digest = sha256(raw).digest()
    return urlsafe_b64encode(digest)


def derive_aesgcm_key(master_key: str) -> bytes:
    """32-byte AES-256 key from master secret."""
    return sha256(master_key.encode("utf-8")).digest()


class SecretBox:
    """Encrypt / decrypt tenant secrets. Never persists plaintext."""

    def __init__(
        self,
        master_key: str | None = None,
        backend: CryptoBackend | str = CryptoBackend.FERNET,
    ) -> None:
        self._master = _require_master_key(master_key)
        if isinstance(backend, str):
            backend = CryptoBackend(backend.lower())
        self.backend = backend
        if self.backend is CryptoBackend.FERNET:
            self._fernet = Fernet(derive_fernet_key(self._master))
            self._aesgcm = None
        else:
            self._fernet = None
            self._aesgcm = AESGCM(derive_aesgcm_key(self._master))

    def encrypt(self, plaintext: str | bytes) -> bytes:
        data = plaintext if isinstance(plaintext, bytes) else plaintext.encode("utf-8")
        if self.backend is CryptoBackend.FERNET:
            assert self._fernet is not None
            return self._fernet.encrypt(data)
        assert self._aesgcm is not None
        nonce = os.urandom(12)
        return nonce + self._aesgcm.encrypt(nonce, data, None)

    def decrypt(self, ciphertext: bytes) -> bytes:
        try:
            if self.backend is CryptoBackend.FERNET:
                assert self._fernet is not None
                return self._fernet.decrypt(ciphertext)
            assert self._aesgcm is not None
            if len(ciphertext) < 13:
                raise DecryptionError("AES-GCM ciphertext too short")
            nonce, body = ciphertext[:12], ciphertext[12:]
            return self._aesgcm.decrypt(nonce, body, None)
        except DecryptionError:
            raise
        except Exception as exc:  # noqa: BLE001 — wrap crypto failures
            raise DecryptionError(str(exc)) from exc

    def decrypt_str(self, ciphertext: bytes) -> str:
        return self.decrypt(ciphertext).decode("utf-8")

    def __repr__(self) -> str:
        return f"SecretBox(backend={self.backend.value!r})"


def encrypt_secret(
    plaintext: str | bytes,
    *,
    master_key: str | None = None,
    backend: str = "fernet",
) -> bytes:
    return SecretBox(master_key=master_key, backend=backend).encrypt(plaintext)


def decrypt_secret(
    ciphertext: bytes,
    *,
    master_key: str | None = None,
    backend: str = "fernet",
) -> bytes:
    return SecretBox(master_key=master_key, backend=backend).decrypt(ciphertext)
