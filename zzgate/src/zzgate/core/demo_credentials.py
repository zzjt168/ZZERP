"""Placeholder demo API credentials for fixture / local runs.

NOT production secrets — never commit real keys.
"""

from __future__ import annotations

import os
from uuid import UUID

DEMO_API_KEY = "demo_api_key_not_real"
DEMO_API_SECRET = "demo_hmac_secret_not_real"
DEMO_TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")


def _env(name: str, default: str = "") -> str:
    return (os.environ.get(name) or default).strip()


def resolve_demo_credentials() -> tuple[str, str, UUID]:
    key = _env("ZZ_DEMO_API_KEY", DEMO_API_KEY)
    secret = _env("ZZ_DEMO_API_SECRET", DEMO_API_SECRET)
    tid_raw = _env("ZZ_DEMO_TENANT_ID", str(DEMO_TENANT_ID))
    return key, secret, UUID(tid_raw)
