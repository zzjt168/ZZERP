"""SecretBox: round-trip + plaintext never written to disk."""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from zzgate.core.crypto import (
    CryptoBackend,
    DecryptionError,
    MasterKeyError,
    SecretBox,
    encrypt_secret,
)


def test_fernet_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZZ_MASTER_KEY", "unit-test-master-key-fernet")
    box = SecretBox(backend=CryptoBackend.FERNET)
    pt = "dsn=Server=EXAMPLE;Pwd=not-real"
    ct = box.encrypt(pt)
    assert isinstance(ct, (bytes, bytearray))
    assert pt.encode() not in ct
    assert box.decrypt_str(ct) == pt


def test_aesgcm_roundtrip(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZZ_MASTER_KEY", "unit-test-master-key-aesgcm")
    box = SecretBox(backend=CryptoBackend.AESGCM)
    pt = b"api-key-placeholder-NOT-REAL"
    ct = box.encrypt(pt)
    assert box.decrypt(ct) == pt


def test_missing_master_key(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("ZZ_MASTER_KEY", raising=False)
    with pytest.raises(MasterKeyError):
        SecretBox()


def test_bad_ciphertext(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZZ_MASTER_KEY", "unit-test-master-key")
    box = SecretBox()
    with pytest.raises(DecryptionError):
        box.decrypt(b"not-a-valid-token")


def test_plaintext_not_written_to_disk(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """Simulate persisting only ciphertext; assert plaintext absent from files."""
    monkeypatch.setenv("ZZ_MASTER_KEY", "disk-safety-master-key")
    secret = "PLAINTEXT_SECRET_MUST_NOT_HIT_DISK_9f3a"
    ct = encrypt_secret(secret, backend="fernet")
    store = tmp_path / "tenant_secret.bin"
    store.write_bytes(ct)

    # Walk tmp_path — no file may contain the plaintext string/bytes
    for path in tmp_path.rglob("*"):
        if not path.is_file():
            continue
        data = path.read_bytes()
        assert secret.encode() not in data
        assert secret not in data.decode("latin-1", errors="ignore")

    # Recover still works from ciphertext file
    box = SecretBox()
    assert box.decrypt_str(store.read_bytes()) == secret


def test_master_key_not_logged_in_repr(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("ZZ_MASTER_KEY", "super-secret-master")
    box = SecretBox()
    assert "super-secret-master" not in repr(box)
    assert "super-secret-master" not in str(box)
