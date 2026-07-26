"""从本机微信附件目录捞取「工作汇报」文件到资料库。

微信 4.x 聊天库加密，读不了群文字；但群里发过的 xlsx/doc 会落在
~/Library/Containers/com.tencent.xinWeChat/.../msg/file/YYYY-MM/ 。
"""
from __future__ import annotations

import hashlib
import json
import re
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any

REPORT_NAME_RE = re.compile(r"(工作汇报|汇报简报|日报|周报|工作总结|工作情况)", re.I)
SKIP_EXT = {".exe", ".dmg", ".pkg", ".zip", ".rar", ".7z"}


def default_wechat_file_roots() -> list[Path]:
    base = Path.home() / "Library/Containers/com.tencent.xinWeChat/Data/Documents/xwechat_files"
    if not base.exists():
        return []
    roots: list[Path] = []
    for wx in base.iterdir():
        if not wx.is_dir():
            continue
        file_root = wx / "msg" / "file"
        if file_root.is_dir():
            roots.append(file_root)
    return roots


def default_wechat_file_root() -> Path | None:
    roots = default_wechat_file_roots()
    if not roots:
        return None
    roots.sort(key=lambda p: sum(1 for _ in p.rglob("*") if _.is_file()), reverse=True)
    return roots[0]


def _is_report_file(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.suffix.lower() in SKIP_EXT:
        return False
    if path.suffix.lower() not in {".xlsx", ".xls", ".xlsm", ".doc", ".docx", ".wps", ".pdf", ".txt", ".md", ".csv"}:
        return False
    return bool(REPORT_NAME_RE.search(path.name))


def _file_fingerprint(path: Path) -> str:
    h = hashlib.sha1()
    h.update(path.name.encode("utf-8", errors="ignore"))
    h.update(str(path.stat().st_size).encode())
    h.update(str(int(path.stat().st_mtime)).encode())
    return h.hexdigest()[:16]


def harvest_wechat_report_files(
    dest_dir: str | Path,
    *,
    wechat_file_root: str | Path | None = None,
    state_path: str | Path | None = None,
) -> dict[str, Any]:
    dest = Path(dest_dir)
    dest.mkdir(parents=True, exist_ok=True)
    if wechat_file_root:
        roots = [Path(wechat_file_root)]
    else:
        roots = default_wechat_file_roots()
    summary: dict[str, Any] = {
        "wechat_file_roots": [str(r) for r in roots],
        "copied": [],
        "skipped_existing": [],
        "errors": [],
        "scanned": 0,
    }
    if not roots:
        summary["errors"].append("未找到本机微信附件目录")
        return summary

    state_file = Path(state_path) if state_path else dest.parent / "_系统" / "wechat_harvest_state.json"
    state_file.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    if state_file.exists():
        try:
            seen = set((json.loads(state_file.read_text(encoding="utf-8")).get("fingerprints") or []))
        except Exception:  # noqa: BLE001
            seen = set()

    for root in roots:
        if not root.exists():
            continue
        for path in sorted(root.rglob("*")):
            if not _is_report_file(path):
                continue
            summary["scanned"] += 1
            fp = _file_fingerprint(path)
            out_name = path.name
            out = dest / out_name
            if out.exists() and fp in seen:
                summary["skipped_existing"].append(out_name)
                continue
            if out.exists() and fp not in seen:
                stem = path.stem
                out = dest / f"{stem}__{fp}{path.suffix}"
            try:
                shutil.copy2(path, out)
                seen.add(fp)
                summary["copied"].append({"from": str(path), "to": str(out)})
            except Exception as e:  # noqa: BLE001
                summary["errors"].append({"file": path.name, "error": str(e)})

    state_file.write_text(
        json.dumps(
            {
                "updated_at": datetime.now().isoformat(timespec="seconds"),
                "fingerprints": sorted(seen),
                "last_copied": len(summary["copied"]),
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    return summary
