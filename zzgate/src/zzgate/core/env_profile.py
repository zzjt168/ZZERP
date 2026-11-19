"""多环境配置档案（必做包 O）：dev / demo / prod 切换，无密钥明文。

档案 YAML 仅承载非密钥参数；``ZZ_MASTER_KEY`` / ``ZZ_DB_URL`` / ``ZZ_GJP_DSN``
等敏感项只允许环境变量。``ZZ_ENV`` 或显式 profile 名选择档案。
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from zzgate.core.config import Settings, load_settings

__all__ = [
    "KNOWN_PROFILES",
    "EnvProfile",
    "PROFILE_BANNED_SECRET_KEYS",
    "default_profiles_dir",
    "list_profiles",
    "load_env_profile",
    "load_settings_for_profile",
    "profile_path",
    "resolve_profile_name",
    "assert_profile_has_no_secrets",
]

KNOWN_PROFILES: tuple[str, ...] = ("dev", "demo", "prod")

# YAML 中禁止出现的明文密钥/连接键（大小写不敏感）
PROFILE_BANNED_SECRET_KEYS = frozenset(
    {
        "master_key",
        "password",
        "pwd",
        "sa_password",
        "dsn",
        "connection_string",
        "api_secret",
        "hmac_secret",
        "webhook_secret",
        "private_key",
        "access_token",
    }
)

_SECRET_VALUE_RE = re.compile(
    r"(?i)(password|pwd|secret|token|api[_-]?key)\s*[:=]\s*\S+"
)


@dataclass(frozen=True)
class EnvProfile:
    """已加载的环境档案（脱敏视图）。"""

    name: str
    path: str
    env: str
    notes: tuple[str, ...] = ()
    raw: dict[str, Any] = field(default_factory=dict, repr=False)

    def as_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "path": self.path,
            "env": self.env,
            "notes": list(self.notes),
            "keys": sorted(self.raw.keys()),
            "has_secrets_in_file": False,
        }


def default_profiles_dir(*, root: Path | None = None) -> Path:
    """``zzgate/config/profiles``（相对包根或显式 root）。"""
    if root is not None:
        return Path(root) / "config" / "profiles"
    # src/zzgate/core/env_profile.py → zzgate/
    here = Path(__file__).resolve()
    pkg_root = here.parents[3]  # .../zzgate
    return pkg_root / "config" / "profiles"


def resolve_profile_name(
    name: str | None = None,
    *,
    environ: dict[str, str] | None = None,
) -> str:
    env = environ if environ is not None else dict(os.environ)
    raw = (name or env.get("ZZ_ENV") or env.get("ZZ_PROFILE") or "dev").strip().lower()
    if raw not in KNOWN_PROFILES:
        raise ValueError(
            f"unknown profile {raw!r}; expected one of {', '.join(KNOWN_PROFILES)}"
        )
    return raw


def profile_path(
    name: str | None = None,
    *,
    profiles_dir: Path | str | None = None,
    environ: dict[str, str] | None = None,
) -> Path:
    resolved = resolve_profile_name(name, environ=environ)
    base = Path(profiles_dir) if profiles_dir else default_profiles_dir()
    path = base / f"{resolved}.yaml"
    if not path.is_file():
        raise FileNotFoundError(f"env profile not found: {path}")
    return path


def list_profiles(*, profiles_dir: Path | str | None = None) -> list[dict[str, Any]]:
    base = Path(profiles_dir) if profiles_dir else default_profiles_dir()
    out: list[dict[str, Any]] = []
    for name in KNOWN_PROFILES:
        path = base / f"{name}.yaml"
        out.append(
            {
                "name": name,
                "path": str(path),
                "exists": path.is_file(),
            }
        )
    return out


def _walk_banned(obj: Any, *, path: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            key = str(k)
            leaf = f"{path}.{key}" if path else key
            if key.lower() in PROFILE_BANNED_SECRET_KEYS:
                hits.append(leaf)
            hits.extend(_walk_banned(v, path=leaf))
    elif isinstance(obj, list):
        for i, item in enumerate(obj):
            hits.extend(_walk_banned(item, path=f"{path}[{i}]"))
    elif isinstance(obj, str):
        # 拒绝看起来像内联密码的值（占位 CHANGE_ME 除外）
        if _SECRET_VALUE_RE.search(obj) and "CHANGE_ME" not in obj.upper():
            hits.append(path or "<root>")
    return hits


def assert_profile_has_no_secrets(data: dict[str, Any], *, source: str = "") -> None:
    hits = _walk_banned(data)
    if hits:
        where = f" in {source}" if source else ""
        raise ValueError(
            f"env profile must not contain secret keys{where}: {', '.join(hits)}; "
            "use ZZ_MASTER_KEY / ZZ_DB_URL / ZZ_GJP_DSN only"
        )


def load_env_profile(
    name: str | None = None,
    *,
    profiles_dir: Path | str | None = None,
    environ: dict[str, str] | None = None,
) -> EnvProfile:
    path = profile_path(name, profiles_dir=profiles_dir, environ=environ)
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    if not isinstance(raw, dict):
        raise ValueError(f"profile root must be a mapping: {path}")
    assert_profile_has_no_secrets(raw, source=str(path))
    resolved = resolve_profile_name(name, environ=environ)
    notes_raw = raw.get("profile_notes") or []
    if isinstance(notes_raw, str):
        notes = (notes_raw,)
    else:
        notes = tuple(str(x) for x in notes_raw)
    return EnvProfile(
        name=resolved,
        path=str(path),
        env=str(raw.get("env") or resolved),
        notes=notes,
        raw=raw,
    )


def load_settings_for_profile(
    name: str | None = None,
    *,
    profiles_dir: Path | str | None = None,
    environ: dict[str, str] | None = None,
) -> tuple[EnvProfile, Settings]:
    """加载档案 YAML + 环境变量 → Settings（密钥仍只来自 env）。"""
    env = dict(environ) if environ is not None else dict(os.environ)
    profile = load_env_profile(name, profiles_dir=profiles_dir, environ=env)
    # 保证 Settings.env 与档案一致（除非调用方已显式设 ZZ_ENV）
    env.setdefault("ZZ_ENV", profile.env)
    settings = load_settings(yaml_path=profile.path, environ=env)
    return profile, settings
