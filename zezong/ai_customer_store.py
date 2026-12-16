"""泽众智管 · AI客户宝独立业务表存储层（T03）。

设计红线（对齐 ZZJT_AI客户宝 V2.0 §6 / §8）：
- 业务表以 ai_customer_ 前缀落在现有 zezong_erp.db，不另起库、不覆盖 ERP 主档。
- 只读复现客户/单据口径；本模块只写 ai_customer_* 独立表，绝不改 products/documents/管家婆。
- 复用 ErpStore 的 data_hub 配置、连接/事务与文件锁 migrate 规范。
- 所有对外发送/写回 ERP 均由上层显式审批后处理，本层只做持久化与幂等。
"""
from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator

from .erp_store import erp_db_path

# 同进程内每个库文件只跑一次 migrate，避免热路径反复抢锁（与 erp_store 同款）
_MIGRATE_DONE: set[str] = set()
_MIGRATE_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS ai_customer_contact (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  partner_id INTEGER,
  corp_id TEXT NOT NULL DEFAULT '',
  external_userid TEXT NOT NULL DEFAULT '',
  owner_userid TEXT NOT NULL DEFAULT '',
  match_state TEXT NOT NULL DEFAULT '待匹配',
  source TEXT NOT NULL DEFAULT '',
  contact_permit TEXT NOT NULL DEFAULT 'unknown',
  created_at TEXT NOT NULL,
  UNIQUE(corp_id, external_userid)
);

CREATE TABLE IF NOT EXISTS ai_customer_profile (
  partner_id INTEGER PRIMARY KEY,
  grade TEXT NOT NULL DEFAULT 'U',
  industry TEXT NOT NULL DEFAULT '',
  purchase_cycle_days INTEGER,
  last_sale_date TEXT,
  last_contact_date TEXT,
  next_follow_date TEXT,
  owner_sales TEXT NOT NULL DEFAULT '',
  updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_customer_touch (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  partner_id INTEGER NOT NULL,
  channel TEXT NOT NULL DEFAULT '',
  content_summary TEXT NOT NULL DEFAULT '',
  evidence_ref TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT '待分析',
  dedupe_key TEXT NOT NULL UNIQUE,
  approver TEXT NOT NULL DEFAULT '',
  retry_count INTEGER NOT NULL DEFAULT 0,
  next_action TEXT NOT NULL DEFAULT '',
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_customer_opportunity (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  partner_id INTEGER NOT NULL,
  sku TEXT NOT NULL DEFAULT '',
  qty REAL NOT NULL DEFAULT 0,
  price REAL NOT NULL DEFAULT 0,
  currency TEXT NOT NULL DEFAULT 'CNY',
  lead_time TEXT NOT NULL DEFAULT '',
  state TEXT NOT NULL DEFAULT '待确认',
  related_order_id INTEGER,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_customer_attribution (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  opportunity_id INTEGER,
  order_id INTEGER NOT NULL,
  attribution_type TEXT NOT NULL DEFAULT '',
  ratio REAL NOT NULL DEFAULT 0,
  finance_reviewed INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS ai_customer_event (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  event_id TEXT NOT NULL UNIQUE,
  verify_state TEXT NOT NULL DEFAULT '',
  process_state TEXT NOT NULL DEFAULT '',
  retry_count INTEGER NOT NULL DEFAULT 0,
  created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_ai_cust_touch_partner ON ai_customer_touch(partner_id);
CREATE INDEX IF NOT EXISTS idx_ai_cust_opp_partner ON ai_customer_opportunity(partner_id);
"""

GRADES = ("S", "A", "B", "C", "D", "U", "X")


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


class AiCustomerStore:
    """AI客户宝独立业务表。cfg 传 {'data_hub': ...}，与 ErpStore 同源同库。"""

    def __init__(self, cfg: dict[str, Any] | None = None) -> None:
        self.cfg = cfg or {}
        self.path: Path = erp_db_path(self.cfg)
        self._init()

    def _init(self) -> None:
        key = str(self.path)
        with _MIGRATE_LOCK:
            if key in _MIGRATE_DONE:
                return
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self._conn() as con:
                con.executescript(SCHEMA)
            _MIGRATE_DONE.add(key)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.path), timeout=30)
        con.row_factory = sqlite3.Row
        try:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("PRAGMA busy_timeout=30000")
        except sqlite3.Error:
            pass
        con.execute("PRAGMA foreign_keys = ON")
        try:
            yield con
            con.commit()
        finally:
            con.close()

    # ---------- 身份绑定 ----------
    def upsert_contact(
        self,
        *,
        corp_id: str,
        external_userid: str,
        owner_userid: str = "",
        partner_id: int | None = None,
        match_state: str = "待匹配",
        source: str = "",
        contact_permit: str = "unknown",
    ) -> tuple[int, bool]:
        """返回 (id, created)。企业+外部联系人唯一；重复仅更新，不新建。"""
        if contact_permit not in ("yes", "no", "unknown"):
            raise ValueError(f"contact_permit 非法: {contact_permit}")
        with self._conn() as con:
            row = con.execute(
                "SELECT id FROM ai_customer_contact WHERE corp_id=? AND external_userid=?",
                (corp_id, external_userid),
            ).fetchone()
            if row:
                con.execute(
                    """UPDATE ai_customer_contact
                       SET owner_userid=?, partner_id=COALESCE(?, partner_id),
                           match_state=?, source=?, contact_permit=?
                       WHERE id=?""",
                    (owner_userid, partner_id, match_state, source, contact_permit, row["id"]),
                )
                return int(row["id"]), False
            cur = con.execute(
                """INSERT INTO ai_customer_contact
                   (partner_id, corp_id, external_userid, owner_userid, match_state, source, contact_permit, created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (partner_id, corp_id, external_userid, owner_userid, match_state, source, contact_permit, _now()),
            )
            return int(cur.lastrowid), True

    def set_contact_permit(self, contact_id: int, permit: str) -> None:
        if permit not in ("yes", "no", "unknown"):
            raise ValueError(f"contact_permit 非法: {permit}")
        with self._conn() as con:
            con.execute("UPDATE ai_customer_contact SET contact_permit=? WHERE id=?", (permit, contact_id))

    # ---------- 客户画像 ----------
    def upsert_profile(
        self,
        partner_id: int,
        *,
        grade: str = "U",
        industry: str = "",
        purchase_cycle_days: int | None = None,
        last_sale_date: str | None = None,
        last_contact_date: str | None = None,
        next_follow_date: str | None = None,
        owner_sales: str = "",
    ) -> None:
        if grade not in GRADES:
            raise ValueError(f"grade 非法: {grade}")
        with self._conn() as con:
            con.execute(
                """INSERT INTO ai_customer_profile
                   (partner_id, grade, industry, purchase_cycle_days, last_sale_date,
                    last_contact_date, next_follow_date, owner_sales, updated_at)
                   VALUES (?,?,?,?,?,?,?,?,?)
                   ON CONFLICT(partner_id) DO UPDATE SET
                     grade=excluded.grade, industry=excluded.industry,
                     purchase_cycle_days=excluded.purchase_cycle_days,
                     last_sale_date=excluded.last_sale_date,
                     last_contact_date=excluded.last_contact_date,
                     next_follow_date=excluded.next_follow_date,
                     owner_sales=excluded.owner_sales,
                     updated_at=excluded.updated_at""",
                (
                    partner_id, grade, industry, purchase_cycle_days, last_sale_date,
                    last_contact_date, next_follow_date, owner_sales, _now(),
                ),
            )

    def get_profile(self, partner_id: int) -> dict[str, Any] | None:
        with self._conn() as con:
            row = con.execute("SELECT * FROM ai_customer_profile WHERE partner_id=?", (partner_id,)).fetchone()
            return dict(row) if row else None

    def list_profiles(self, *, grade: str | None = None) -> list[dict[str, Any]]:
        with self._conn() as con:
            if grade:
                rows = con.execute("SELECT * FROM ai_customer_profile WHERE grade=?", (grade,)).fetchall()
            else:
                rows = con.execute("SELECT * FROM ai_customer_profile").fetchall()
            return [dict(r) for r in rows]

    # ---------- 触达/任务（幂等） ----------
    def add_touch(
        self,
        *,
        partner_id: int,
        dedupe_key: str,
        channel: str = "",
        content_summary: str = "",
        evidence_ref: str = "",
        state: str = "待分析",
        next_action: str = "",
    ) -> tuple[int, bool]:
        """返回 (id, created)。dedupe_key 冲突即视为已存在，不重复建任务。"""
        with self._conn() as con:
            row = con.execute(
                "SELECT id FROM ai_customer_touch WHERE dedupe_key=?", (dedupe_key,)
            ).fetchone()
            if row:
                return int(row["id"]), False
            cur = con.execute(
                """INSERT INTO ai_customer_touch
                   (partner_id, channel, content_summary, evidence_ref, state, dedupe_key, next_action, created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (partner_id, channel, content_summary, evidence_ref, state, dedupe_key, next_action, _now()),
            )
            return int(cur.lastrowid), True

    def set_touch_state(self, touch_id: int, state: str, *, approver: str = "") -> None:
        with self._conn() as con:
            con.execute(
                "UPDATE ai_customer_touch SET state=?, approver=? WHERE id=?",
                (state, approver, touch_id),
            )

    def list_touches(self, *, partner_id: int | None = None, state: str | None = None) -> list[dict[str, Any]]:
        clauses, args = [], []
        if partner_id is not None:
            clauses.append("partner_id=?")
            args.append(partner_id)
        if state:
            clauses.append("state=?")
            args.append(state)
        where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
        with self._conn() as con:
            rows = con.execute(f"SELECT * FROM ai_customer_touch{where}", args).fetchall()
            return [dict(r) for r in rows]

    # ---------- 商机/报价（独立表，禁止污染产品档） ----------
    def add_opportunity(
        self,
        *,
        partner_id: int,
        sku: str = "",
        qty: float = 0,
        price: float = 0,
        currency: str = "CNY",
        lead_time: str = "",
        state: str = "待确认",
    ) -> int:
        with self._conn() as con:
            cur = con.execute(
                """INSERT INTO ai_customer_opportunity
                   (partner_id, sku, qty, price, currency, lead_time, state, created_at)
                   VALUES (?,?,?,?,?,?,?,?)""",
                (partner_id, sku, qty, price, currency, lead_time, state, _now()),
            )
            return int(cur.lastrowid)

    def list_opportunities(self, *, partner_id: int | None = None) -> list[dict[str, Any]]:
        with self._conn() as con:
            if partner_id is not None:
                rows = con.execute(
                    "SELECT * FROM ai_customer_opportunity WHERE partner_id=?", (partner_id,)
                ).fetchall()
            else:
                rows = con.execute("SELECT * FROM ai_customer_opportunity").fetchall()
            return [dict(r) for r in rows]

    # ---------- 归因 ----------
    def add_attribution(
        self,
        *,
        order_id: int,
        opportunity_id: int | None = None,
        attribution_type: str = "",
        ratio: float = 0,
    ) -> int:
        if attribution_type not in ("AI独立开发", "AI激活", "AI辅助成交", ""):
            raise ValueError(f"attribution_type 非法: {attribution_type}")
        if not 0 <= ratio <= 1:
            raise ValueError(f"ratio 越界: {ratio}")
        with self._conn() as con:
            cur = con.execute(
                """INSERT INTO ai_customer_attribution
                   (opportunity_id, order_id, attribution_type, ratio, created_at)
                   VALUES (?,?,?,?,?)""",
                (opportunity_id, order_id, attribution_type, ratio, _now()),
            )
            return int(cur.lastrowid)

    def list_attributions(self, *, order_id: int | None = None) -> list[dict[str, Any]]:
        with self._conn() as con:
            if order_id is not None:
                rows = con.execute(
                    "SELECT * FROM ai_customer_attribution WHERE order_id=?", (order_id,)
                ).fetchall()
            else:
                rows = con.execute("SELECT * FROM ai_customer_attribution").fetchall()
            return [dict(r) for r in rows]

    # ---------- 事件去重（幂等） ----------
    def record_event(
        self,
        *,
        event_id: str,
        verify_state: str = "",
        process_state: str = "",
    ) -> tuple[int, bool]:
        """返回 (id, created)。event_id 重复即返回既有记录，调用方据此跳过重复处理。"""
        with self._conn() as con:
            row = con.execute(
                "SELECT id FROM ai_customer_event WHERE event_id=?", (event_id,)
            ).fetchone()
            if row:
                return int(row["id"]), False
            cur = con.execute(
                """INSERT INTO ai_customer_event
                   (event_id, verify_state, process_state, created_at)
                   VALUES (?,?,?,?)""",
                (event_id, verify_state, process_state, _now()),
            )
            return int(cur.lastrowid), True

    def bump_event_retry(self, event_id: str) -> None:
        with self._conn() as con:
            con.execute(
                "UPDATE ai_customer_event SET retry_count=retry_count+1 WHERE event_id=?",
                (event_id,),
            )
