"""账套备份 / 还原 / 系统初始化（只动泽众自己的 `_系统/zezong_erp.db`，不碰管家婆）。

设计要点（高危操作，宁可啰嗦）：
- 备份用 sqlite 在线备份 API（WAL 下也一致），写到 `_系统/backups/`，先写 `.part` 再改名，并对副本做 integrity_check；
- 还原 / 初始化 / 成本重算前都会先自动打一个「备份点」，备份点失败则整个操作不执行；
- 还原把备份内容原子地写回正在用的库（sqlite 备份 API，失败自动回滚），而不是替换文件，进行中的连接不会指向被删文件；
- 初始化只清「业务数据」（单据 / 库存 / 流水 / 调整单），可选连同商品与往来档案一起清；设置、操作员、权限一律不动；
- 所有动作写 `backups/audit.jsonl`（时间 / 谁 / 做了什么 / 结果），方便事后追查。
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

from .erp_store import ErpStore, erp_db_path

BACKUP_DIR_NAME = "backups"
KINDS = ("manual", "pre_restore", "pre_init", "pre_cost_recalc")
KIND_LABELS = {
    "manual": "手动备份",
    "pre_restore": "还原前自动备份",
    "pre_init": "初始化前自动备份",
    "pre_cost_recalc": "成本重算前自动备份",
}
NAME_RE = re.compile(r"^zezong_erp-(\d{8})-(\d{6})(?:-(\d{2}))?-(manual|pre_restore|pre_init|pre_cost_recalc)$")

RESTORE_CONFIRM = "确认还原"
INIT_CONFIRM = "确认初始化"
RECALC_CONFIRM = "确认重算"

# 初始化清理范围（顺序即删除顺序，先子表后主表）
BUSINESS_TABLES = (
    "adjust_lines",
    "adjust_docs",
    "doc_shares",
    "document_lines",
    "stock_moves",
    "documents",
    "inventory",
    "product_stock_wh",
)
ARCHIVE_TABLES = (
    "product_units",
    "product_prices",
    "product_bounds",
    "products",
    "product_categories",
    "partners",
)
BUSINESS_SETTING_KEYS = ("stock_closings", "stock_closing_latest")
INIT_MODES = {
    "business": {
        "label": "只清业务数据",
        "desc": "清空所有单据、库存、库存流水、调价 / 成本调整单、单据分享；保留商品、客户、供应商、仓库等档案。",
        "tables": BUSINESS_TABLES,
    },
    "all": {
        "label": "清空业务数据 + 商品 / 往来档案",
        "desc": "在「只清业务数据」之外，再清空商品、商品分类 / 单位 / 价格、客户与供应商档案；回到几乎全空的账套。",
        "tables": BUSINESS_TABLES + ARCHIVE_TABLES,
    },
}
COUNT_TABLES = (
    ("products", "商品"),
    ("partners", "客户 / 供应商"),
    ("documents", "单据"),
    ("document_lines", "单据明细"),
    ("inventory", "库存记录"),
    ("stock_moves", "库存流水"),
)

_LOCK = threading.RLock()


class BackupError(ValueError):
    pass


def backup_dir(cfg: dict[str, Any] | None) -> Path:
    d = erp_db_path(cfg).parent / BACKUP_DIR_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def _now() -> datetime:
    return datetime.now()


def _table_exists(con: sqlite3.Connection, name: str) -> bool:
    return con.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone() is not None


def _count(con: sqlite3.Connection, table: str) -> int:
    if not _table_exists(con, table):
        return 0
    return int(con.execute(f'SELECT COUNT(*) FROM "{table}"').fetchone()[0])


def _counts(con: sqlite3.Connection) -> dict[str, Any]:
    out: dict[str, Any] = {t: _count(con, t) for t, _ in COUNT_TABLES}
    if _table_exists(con, "documents"):
        out["documents_confirmed"] = int(con.execute("SELECT COUNT(*) FROM documents WHERE status='confirmed'").fetchone()[0])
        row = con.execute("SELECT MAX(doc_date) FROM documents").fetchone()
        out["latest_doc_date"] = row[0] if row and row[0] else ""
    else:
        out["documents_confirmed"] = 0
        out["latest_doc_date"] = ""
    return out


def _connect_live(cfg: dict[str, Any]) -> sqlite3.Connection:
    con = sqlite3.connect(str(erp_db_path(cfg)), timeout=30)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA busy_timeout=30000")
    return con


def _open_ro(path: Path) -> sqlite3.Connection:
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True, timeout=30)
    con.row_factory = sqlite3.Row
    return con


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _check_file(path: Path) -> dict[str, Any]:
    """备份文件体检：能打开、integrity_check 通过、含账套核心表；返回计数。"""
    if not path.is_file():
        raise BackupError("备份文件不存在")
    try:
        con = _open_ro(path)
    except sqlite3.Error as e:
        raise BackupError(f"备份文件无法打开：{e}") from e
    try:
        try:
            res = con.execute("PRAGMA integrity_check").fetchall()
        except sqlite3.Error as e:
            raise BackupError(f"备份文件已损坏：{e}") from e
        if not res or str(res[0][0]).lower() != "ok":
            raise BackupError("备份文件完整性检查未通过，已拒绝使用")
        for t in ("documents", "products", "inventory"):
            if not _table_exists(con, t):
                raise BackupError(f"备份文件不是泽众账套库（缺少 {t} 表）")
        return _counts(con)
    finally:
        con.close()


def _audit(cfg: dict[str, Any], event: dict[str, Any]) -> None:
    rec = {"at": _now().strftime("%Y-%m-%d %H:%M:%S"), **event}
    try:
        with (backup_dir(cfg) / "audit.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass


def recent_events(cfg: dict[str, Any], limit: int = 20) -> list[dict[str, Any]]:
    p = backup_dir(cfg) / "audit.jsonl"
    if not p.is_file():
        return []
    rows: list[dict[str, Any]] = []
    for line in p.read_text(encoding="utf-8").splitlines()[-max(1, limit):]:
        try:
            rows.append(json.loads(line))
        except ValueError:
            continue
    rows.reverse()
    return rows


def _meta_path(db: Path) -> Path:
    return db.with_suffix(".json")


def _read_meta(db: Path) -> dict[str, Any]:
    stem = db.stem
    m = NAME_RE.match(stem)
    meta: dict[str, Any] = {}
    mp = _meta_path(db)
    if mp.is_file():
        try:
            meta = json.loads(mp.read_text(encoding="utf-8"))
        except ValueError:
            meta = {}
    kind = meta.get("kind") or (m.group(4) if m else "manual")
    created = meta.get("created_at")
    if not created and m:
        d, t = m.group(1), m.group(2)
        created = f"{d[:4]}-{d[4:6]}-{d[6:]} {t[:2]}:{t[2:4]}:{t[4:]}"
    return {
        "id": stem,
        "kind": kind,
        "kind_label": KIND_LABELS.get(kind, kind),
        "label": meta.get("label") or "",
        "created_at": created or "",
        "created_by": meta.get("created_by") or "",
        "size": db.stat().st_size,
        "sha256": meta.get("sha256") or "",
        "counts": meta.get("counts") or {},
        "has_meta": bool(meta),
    }


def list_backups(cfg: dict[str, Any]) -> list[dict[str, Any]]:
    d = backup_dir(cfg)
    rows = [_read_meta(p) for p in d.glob("zezong_erp-*.db") if NAME_RE.match(p.stem)]
    rows.sort(key=lambda r: r["id"], reverse=True)
    return rows


def _resolve(cfg: dict[str, Any], backup_id: str) -> Path:
    bid = str(backup_id or "").strip()
    if not NAME_RE.match(bid):
        raise BackupError("备份编号不合法")
    p = backup_dir(cfg) / f"{bid}.db"
    if not p.is_file():
        raise BackupError("找不到这个备份")
    return p


def live_summary(cfg: dict[str, Any]) -> dict[str, Any]:
    p = erp_db_path(cfg)
    ErpStore(cfg)
    con = _connect_live(cfg)
    try:
        counts = _counts(con)
    finally:
        con.close()
    return {"db_name": p.name, "size": p.stat().st_size if p.exists() else 0, "counts": counts}


def create_backup(cfg: dict[str, Any], *, kind: str = "manual", label: str = "", user: str = "") -> dict[str, Any]:
    if kind not in KINDS:
        raise BackupError("备份类型不合法")
    label = str(label or "").strip()[:60]
    with _LOCK:
        ErpStore(cfg)
        d = backup_dir(cfg)
        now = _now()
        base = f"zezong_erp-{now.strftime('%Y%m%d-%H%M%S')}"
        stem = f"{base}-{kind}"
        n = 0
        while (d / f"{stem}.db").exists():
            n += 1
            stem = f"{base}-{n:02d}-{kind}"
        final = d / f"{stem}.db"
        part = d / f"{stem}.db.part"
        src = _connect_live(cfg)
        dst = None
        try:
            dst = sqlite3.connect(str(part))
            src.backup(dst)
            dst.execute("PRAGMA journal_mode=DELETE")
            dst.close()
            dst = None
            counts = _check_file(part)
            os.replace(part, final)
        except Exception as e:  # noqa: BLE001
            if dst is not None:
                dst.close()
            part.unlink(missing_ok=True)
            _audit(cfg, {"action": "backup", "kind": kind, "user": user, "ok": False, "error": str(e)})
            if isinstance(e, BackupError):
                raise
            raise BackupError(f"备份失败：{e}") from e
        finally:
            src.close()
        meta = {
            "kind": kind,
            "label": label,
            "created_at": now.strftime("%Y-%m-%d %H:%M:%S"),
            "created_by": user,
            "sha256": _sha256(final),
            "counts": counts,
        }
        _meta_path(final).write_text(json.dumps(meta, ensure_ascii=False), encoding="utf-8")
        _audit(cfg, {"action": "backup", "kind": kind, "id": stem, "label": label, "user": user, "ok": True})
        return _read_meta(final)


def verify_backup(cfg: dict[str, Any], backup_id: str) -> dict[str, Any]:
    p = _resolve(cfg, backup_id)
    meta = _read_meta(p)
    counts = _check_file(p)
    sha_ok = None
    if meta["sha256"]:
        sha_ok = _sha256(p) == meta["sha256"]
        if not sha_ok:
            raise BackupError("备份文件校验和与登记不符，疑似被改动，已拒绝使用")
    return {**meta, "counts": counts, "sha_ok": sha_ok}


def restore_preview(cfg: dict[str, Any], backup_id: str) -> dict[str, Any]:
    info = verify_backup(cfg, backup_id)
    cur = live_summary(cfg)
    b, c = info["counts"], cur["counts"]
    rows = []
    for key, label in (*COUNT_TABLES[:3], ("documents_confirmed", "已过账单据"), ("inventory", "库存记录")):
        rows.append({"key": key, "label": label, "current": int(c.get(key) or 0), "backup": int(b.get(key) or 0)})
    warnings: list[str] = []
    lost = int(c.get("documents") or 0) - int(b.get("documents") or 0)
    if lost > 0:
        warnings.append(f"该备份之后新增了约 {lost} 张单据，还原后这些单据会消失。")
    if str(c.get("latest_doc_date") or "") > str(b.get("latest_doc_date") or ""):
        warnings.append(f"当前最新单据日期 {c.get('latest_doc_date')}，晚于备份里的 {b.get('latest_doc_date') or '（无单据）'}。")
    return {
        "backup": info,
        "current": cur,
        "rows": rows,
        "warnings": warnings,
        "will_backup_first": True,
        "latest_doc_date": {"current": c.get("latest_doc_date") or "", "backup": b.get("latest_doc_date") or ""},
    }


def _refresh_schema(cfg: dict[str, Any]) -> None:
    """还原了旧版本备份后，补齐当前代码需要的新列 / 新表。"""
    from . import erp_store

    from .goods_store import GoodsStore

    erp_store._ERP_MIGRATE_DONE.discard(str(erp_db_path(cfg)))  # noqa: SLF001
    ErpStore(cfg)
    GoodsStore(cfg)


def restore_backup(cfg: dict[str, Any], backup_id: str, *, confirm: str, ack: bool, user: str = "") -> dict[str, Any]:
    if str(confirm or "").strip() != RESTORE_CONFIRM:
        raise BackupError(f"请输入确认词「{RESTORE_CONFIRM}」")
    if not ack:
        raise BackupError("请先勾选风险提示")
    with _LOCK:
        info = verify_backup(cfg, backup_id)
        src_path = _resolve(cfg, backup_id)
        pre = create_backup(cfg, kind="pre_restore", label=f"还原到 {info['id']} 之前", user=user)
        src = _open_ro(src_path)
        dst = sqlite3.connect(str(erp_db_path(cfg)), timeout=30)
        try:
            dst.execute("PRAGMA busy_timeout=30000")
            src.backup(dst)
        except Exception as e:  # noqa: BLE001
            _audit(cfg, {"action": "restore", "id": info["id"], "user": user, "ok": False, "pre_backup": pre["id"], "error": str(e)})
            raise BackupError(f"还原失败，当前账套未被改动：{e}") from e
        finally:
            src.close()
            dst.close()
        _refresh_schema(cfg)
        _audit(cfg, {"action": "restore", "id": info["id"], "user": user, "ok": True, "pre_backup": pre["id"]})
        return {"restored": info, "pre_backup": pre, "current": live_summary(cfg)}


def init_status(cfg: dict[str, Any]) -> dict[str, Any]:
    cur = live_summary(cfg)
    c = cur["counts"]
    has_business = any(int(c.get(k) or 0) > 0 for k in ("documents", "inventory", "stock_moves"))
    backups = list_backups(cfg)
    return {
        **cur,
        "has_business": has_business,
        "has_archives": int(c.get("products") or 0) + int(c.get("partners") or 0) > 0,
        "latest_backup": backups[0] if backups else None,
        "modes": {k: {"label": v["label"], "desc": v["desc"]} for k, v in INIT_MODES.items()},
        "confirm_word": INIT_CONFIRM,
    }


def init_preview(cfg: dict[str, Any], mode: str) -> dict[str, Any]:
    spec = INIT_MODES.get(mode)
    if not spec:
        raise BackupError("初始化范围不合法")
    ErpStore(cfg)
    con = _connect_live(cfg)
    try:
        rows = [{"table": t, "rows": _count(con, t)} for t in spec["tables"] if _table_exists(con, t)]
    finally:
        con.close()
    keep = ["系统设置 / 操作员 / 岗位权限", "仓库档案与各类设置", "登录会话"]
    if mode == "business":
        keep = ["商品、商品分类 / 单位 / 价格", "客户、供应商档案"] + keep
    return {"mode": mode, "label": spec["label"], "desc": spec["desc"], "rows": rows, "total_rows": sum(r["rows"] for r in rows), "keep": keep}


def system_init(
    cfg: dict[str, Any],
    mode: str,
    *,
    confirm: str,
    db_name: str,
    ack_business: bool = False,
    ack_archives: bool = False,
    user: str = "",
) -> dict[str, Any]:
    spec = INIT_MODES.get(mode)
    if not spec:
        raise BackupError("初始化范围不合法")
    if str(confirm or "").strip() != INIT_CONFIRM:
        raise BackupError(f"请输入确认词「{INIT_CONFIRM}」")
    expected_db = erp_db_path(cfg).name
    if str(db_name or "").strip() != expected_db:
        raise BackupError(f"请输入要初始化的账套库名「{expected_db}」")
    with _LOCK:
        st = init_status(cfg)
        if st["has_business"] and not ack_business:
            raise BackupError("账套里已有业务数据，请勾选「我知道会清空已有单据与库存」")
        if mode == "all" and st["has_archives"] and not ack_archives:
            raise BackupError("该范围还会清空商品与往来档案，请勾选对应风险提示")
        pre = create_backup(cfg, kind="pre_init", label=f"初始化（{spec['label']}）之前", user=user)
        con = sqlite3.connect(str(erp_db_path(cfg)), timeout=30, isolation_level=None)
        deleted: dict[str, int] = {}
        try:
            con.execute("PRAGMA busy_timeout=30000")
            con.execute("PRAGMA foreign_keys=ON")
            con.execute("BEGIN IMMEDIATE")
            for t in spec["tables"]:
                if not _table_exists(con, t):
                    continue
                n = int(con.execute(f'SELECT COUNT(*) FROM "{t}"').fetchone()[0])
                con.execute(f'DELETE FROM "{t}"')
                deleted[t] = n
            if deleted:
                marks = ",".join("?" for _ in deleted)
                if _table_exists(con, "sqlite_sequence"):
                    con.execute(f"DELETE FROM sqlite_sequence WHERE name IN ({marks})", tuple(deleted))
            if _table_exists(con, "erp_settings"):
                marks = ",".join("?" for _ in BUSINESS_SETTING_KEYS)
                con.execute(f"DELETE FROM erp_settings WHERE key IN ({marks})", BUSINESS_SETTING_KEYS)
            con.execute("COMMIT")
        except Exception as e:  # noqa: BLE001
            try:
                con.execute("ROLLBACK")
            except sqlite3.Error:
                pass
            _audit(cfg, {"action": "init", "mode": mode, "user": user, "ok": False, "pre_backup": pre["id"], "error": str(e)})
            raise BackupError(f"初始化失败，已回滚，账套未被改动：{e}") from e
        finally:
            con.close()
        _audit(cfg, {"action": "init", "mode": mode, "user": user, "ok": True, "pre_backup": pre["id"], "deleted": deleted})
        return {"mode": mode, "label": spec["label"], "deleted": deleted, "total_deleted": sum(deleted.values()), "pre_backup": pre, "current": live_summary(cfg)}
