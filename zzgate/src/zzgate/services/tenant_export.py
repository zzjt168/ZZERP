"""租户数据导出包：脱敏 CSV zip（包 U）。

旁路只读；手机号脱敏；禁止写入密钥/连接串；默认用演示包。
"""

from __future__ import annotations

import csv
import io
import json
import zipfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterable

from zzgate.services.ar_aging import mask_phone
from zzgate.services.demo_tenant import DemoPack, build_demo_pack

TENANT_EXPORT_ACTION = "tenant.export.desensitized"
SECRET_FIELD_HINTS = (
    "password",
    "secret",
    "api_key",
    "apikey",
    "token",
    "dsn",
    "connection",
    "master_key",
)


@dataclass
class TenantExportManifest:
    tenant_id: str
    tenant_code: str
    generated_at: str
    files: list[dict[str, Any]] = field(default_factory=list)
    desensitized: bool = True
    note: str = "旁路只读；手机号已脱敏；无真实密钥"

    def as_dict(self) -> dict[str, Any]:
        return {
            "tenant_id": self.tenant_id,
            "tenant_code": self.tenant_code,
            "generated_at": self.generated_at,
            "desensitized": self.desensitized,
            "files": list(self.files),
            "note": self.note,
            "action": TENANT_EXPORT_ACTION,
        }


def _strip_secrets(row: dict[str, Any]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for k, v in row.items():
        key_l = str(k).lower()
        if any(h in key_l for h in SECRET_FIELD_HINTS):
            continue
        out[k] = v
    return out


def _desensitize_partner(row: dict[str, Any]) -> dict[str, Any]:
    clean = _strip_secrets(row)
    phone = clean.pop("phone", None)
    if phone is not None:
        clean["phone_masked"] = mask_phone(str(phone))
    elif "phone_masked" in clean:
        clean["phone_masked"] = mask_phone(str(clean.get("phone_masked") or ""))
    return clean


def _rows_to_csv(rows: Iterable[dict[str, Any]]) -> str:
    materialized = [dict(r) for r in rows]
    if not materialized:
        return ""
    fieldnames: list[str] = []
    seen: set[str] = set()
    for row in materialized:
        for k in row:
            if k not in seen:
                seen.add(k)
                fieldnames.append(k)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for row in materialized:
        writer.writerow(
            {
                k: (
                    json.dumps(v, ensure_ascii=False)
                    if isinstance(v, (dict, list))
                    else v
                )
                for k, v in row.items()
            }
        )
    return buf.getvalue()


def _pack_tables(pack: DemoPack) -> dict[str, list[dict[str, Any]]]:
    return {
        "products": [_strip_secrets(r) for r in pack.products],
        "partners": [_desensitize_partner(r) for r in pack.partners],
        "docs": [_strip_secrets(r) for r in pack.docs],
        "lines": [_strip_secrets(r) for r in pack.lines],
        "stock": [_strip_secrets(r) for r in pack.stock],
        "dead_letters": [_strip_secrets(r) for r in pack.dead_letters],
    }


def build_tenant_export_zip(
    pack: DemoPack | None = None,
    *,
    include_quality_issues: bool = False,
) -> tuple[bytes, TenantExportManifest]:
    """生成脱敏 CSV zip；返回 (zip_bytes, manifest)。"""
    pack = pack or build_demo_pack(include_quality_issues=include_quality_issues)
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    tables = _pack_tables(pack)
    manifest = TenantExportManifest(
        tenant_id=pack.tenant_id,
        tenant_code=pack.tenant_code,
        generated_at=generated_at,
    )

    buf = io.BytesIO()
    with zipfile.ZipFile(buf, mode="w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name, rows in tables.items():
            csv_body = _rows_to_csv(rows)
            filename = f"{name}.csv"
            zf.writestr(filename, csv_body)
            manifest.files.append(
                {
                    "name": filename,
                    "rows": len(rows),
                    "bytes": len(csv_body.encode("utf-8")),
                }
            )
        meta = {
            "tenant_id": pack.tenant_id,
            "tenant_code": pack.tenant_code,
            "tenant_name": pack.tenant_name,
            "quality": dict(pack.quality),
            "meta": {
                **dict(pack.meta),
                "desensitized": True,
                "generated_at": generated_at,
            },
        }
        meta_json = json.dumps(meta, ensure_ascii=False, indent=2) + "\n"
        zf.writestr("manifest.json", meta_json)
        manifest.files.append(
            {
                "name": "manifest.json",
                "rows": 1,
                "bytes": len(meta_json.encode("utf-8")),
            }
        )
        zf.writestr(
            "README.txt",
            "ZZGate tenant export (desensitized CSV).\n"
            "Read-only bypass; phones masked; no real secrets.\n",
        )

    return buf.getvalue(), manifest


def write_tenant_export_zip(
    path: Path | str,
    pack: DemoPack | None = None,
    *,
    include_quality_issues: bool = False,
) -> tuple[Path, TenantExportManifest]:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    blob, manifest = build_tenant_export_zip(
        pack, include_quality_issues=include_quality_issues
    )
    out.write_bytes(blob)
    return out, manifest


__all__ = [
    "TENANT_EXPORT_ACTION",
    "TenantExportManifest",
    "build_tenant_export_zip",
    "write_tenant_export_zip",
]
