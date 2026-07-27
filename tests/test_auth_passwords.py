from __future__ import annotations

from pathlib import Path

from zezong.auth_passwords import FALLBACK_PLAIN, reset_password_to_default, verify_password


def test_ai_password_reset_is_random(tmp_path: Path) -> None:
    cfg = {"data_hub": str(tmp_path), "access": {"require_password": True}}

    first = reset_password_to_default("AI·Codex", cfg)
    second = reset_password_to_default("AI·Codex", cfg)

    assert first != FALLBACK_PLAIN
    assert second != FALLBACK_PLAIN
    assert first != second
    assert len(second) >= 18
    assert verify_password("AI·Codex", second, cfg)
    assert not verify_password("AI·Codex", first, cfg)
