"""环境档案 API（必做包 O）：dev/demo/prod 列表与详情（无密钥）。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request

from zzgate.api.auth import HmacAuth
from zzgate.api.middleware import get_request_id
from zzgate.api.responses import ok_response
from zzgate.core.env_profile import (
    KNOWN_PROFILES,
    list_profiles,
    load_env_profile,
    load_settings_for_profile,
)

router = APIRouter(prefix="/ops/env-profiles", tags=["env-profiles"])


@router.get("")
def env_profiles_list(request: Request, _auth: HmacAuth) -> dict:
    rows = list_profiles()
    return ok_response(
        request_id=get_request_id(request),
        data={
            "profiles": rows,
            "known": list(KNOWN_PROFILES),
            "note": "无密钥明文；ZZ_MASTER_KEY / ZZ_DB_URL / ZZ_GJP_DSN 仅环境变量",
        },
    )


@router.get("/{name}")
def env_profile_get(name: str, request: Request, _auth: HmacAuth) -> dict:
    try:
        profile, settings = load_settings_for_profile(name)
    except (ValueError, FileNotFoundError) as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    return ok_response(
        request_id=get_request_id(request),
        data={
            "profile": profile.as_dict(),
            "settings": {
                "env": settings.env,
                "has_master_key": settings.has_master_key,
                "crypto_backend": settings.crypto_backend.value,
                "sync_cron": settings.sync.schedule_cron,
                "retention_dry_run": settings.retention.dry_run,
                "db_url_placeholder": "CHANGE_ME" in (settings.db_url or ""),
            },
        },
    )
