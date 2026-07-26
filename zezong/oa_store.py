"""泽众智管 · OA 审批 / 待办存储（SQLite）。

与人效库可同路径目录，文件名 zezong_oa.db。
"""
from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS approvals (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  applicant TEXT NOT NULL,
  status TEXT NOT NULL DEFAULT 'pending',
  payload_json TEXT NOT NULL DEFAULT '{}',
  created_at TEXT NOT NULL,
  updated_at TEXT NOT NULL,
  decided_by TEXT,
  decided_at TEXT,
  decide_note TEXT
);
CREATE INDEX IF NOT EXISTS idx_appr_status ON approvals(status);
CREATE INDEX IF NOT EXISTS idx_appr_applicant ON approvals(applicant);
CREATE INDEX IF NOT EXISTS idx_appr_kind ON approvals(kind);

CREATE TABLE IF NOT EXISTS notifications (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  user_name TEXT NOT NULL,
  kind TEXT NOT NULL,
  title TEXT NOT NULL,
  body TEXT NOT NULL DEFAULT '',
  ref_type TEXT,
  ref_id INTEGER,
  read_at TEXT,
  created_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_notif_user ON notifications(user_name, read_at);
"""

KIND_LABELS = {
    "leave": "请假",
    "expense": "报销",
    "seal_use": "用章申请",
}


def oa_db_path(cfg: dict[str, Any]) -> Path:
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    sys_dir = hub / "_系统"
    sys_dir.mkdir(parents=True, exist_ok=True)
    # 允许 config 覆盖
    custom = (cfg.get("oa") or {}).get("db_path")
    if custom:
        return Path(custom)
    return sys_dir / "zezong_oa.db"


class OaStore:
    def __init__(self, cfg: dict[str, Any]) -> None:
        self.path = oa_db_path(cfg)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._conn() as c:
            c.executescript(SCHEMA)

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        con = sqlite3.connect(str(self.path))
        con.row_factory = sqlite3.Row
        try:
            yield con
            con.commit()
        finally:
            con.close()

    def create_approval(
        self,
        *,
        kind: str,
        applicant: str,
        title: str,
        payload: dict[str, Any],
        notify_users: list[str],
    ) -> dict[str, Any]:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._conn() as c:
            cur = c.execute(
                """
                INSERT INTO approvals(kind, title, applicant, status, payload_json, created_at, updated_at)
                VALUES (?,?,?,?,?,?,?)
                """,
                (kind, title, applicant, "pending", json.dumps(payload, ensure_ascii=False), now, now),
            )
            aid = int(cur.lastrowid)
            label = KIND_LABELS.get(kind, kind)
            for u in notify_users:
                if not u or u == applicant:
                    continue
                c.execute(
                    """
                    INSERT INTO notifications(user_name, kind, title, body, ref_type, ref_id, created_at)
                    VALUES (?,?,?,?,?,?,?)
                    """,
                    (
                        u,
                        "approval_pending",
                        f"待审批 · {label}",
                        f"{applicant} 提交了「{title}」，请尽快处理。",
                        "approval",
                        aid,
                        now,
                    ),
                )
        return self.get_approval(aid) or {"id": aid}

    def get_approval(self, aid: int) -> dict[str, Any] | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM approvals WHERE id=?", (aid,)).fetchone()
        return self._appr_row(row) if row else None

    def list_approvals_for_user(
        self,
        user: str,
        *,
        scope: str = "todo",
        can_approve_ids: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """scope: todo=待我批+我的待审通知相关; mine=我发起的; all_pending 由调用方过滤."""
        with self._conn() as c:
            if scope == "mine":
                rows = c.execute(
                    "SELECT * FROM approvals WHERE applicant=? ORDER BY id DESC LIMIT 50",
                    (user,),
                ).fetchall()
            elif scope == "todo":
                # 待我审批：pending 且 id 在 can_approve 集合（由规则算出候选后过滤）
                rows = c.execute(
                    "SELECT * FROM approvals WHERE status='pending' ORDER BY id DESC LIMIT 80"
                ).fetchall()
            else:
                rows = c.execute(
                    "SELECT * FROM approvals ORDER BY id DESC LIMIT 50"
                ).fetchall()
        out = [self._appr_row(r) for r in rows]
        if scope == "todo" and can_approve_ids is not None:
            allow = set(can_approve_ids)
            out = [a for a in out if a["id"] in allow]
        return out

    def decide(
        self,
        aid: int,
        *,
        decided_by: str,
        approve: bool,
        note: str = "",
    ) -> dict[str, Any]:
        ap = self.get_approval(aid)
        if not ap:
            raise ValueError("单据不存在")
        if ap["status"] != "pending":
            raise ValueError("该单已处理过")
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        status = "approved" if approve else "rejected"
        with self._conn() as c:
            c.execute(
                """
                UPDATE approvals
                SET status=?, decided_by=?, decided_at=?, decide_note=?, updated_at=?
                WHERE id=?
                """,
                (status, decided_by, now, note or "", now, aid),
            )
            label = KIND_LABELS.get(ap["kind"], ap["kind"])
            result = "已通过" if approve else "已驳回"
            c.execute(
                """
                INSERT INTO notifications(user_name, kind, title, body, ref_type, ref_id, created_at)
                VALUES (?,?,?,?,?,?,?)
                """,
                (
                    ap["applicant"],
                    "approval_done",
                    f"{label}{result}",
                    f"审批人：{decided_by}" + (f"。备注：{note}" if note else ""),
                    "approval",
                    aid,
                    now,
                ),
            )
            # 关掉其它人同单的待办通知（标已读）
            c.execute(
                """
                UPDATE notifications SET read_at=?
                WHERE ref_type='approval' AND ref_id=? AND kind='approval_pending' AND read_at IS NULL
                """,
                (now, aid),
            )
        return self.get_approval(aid) or ap

    def list_notifications(self, user: str, *, unread_only: bool = False, limit: int = 40) -> list[dict[str, Any]]:
        with self._conn() as c:
            if unread_only:
                rows = c.execute(
                    """
                    SELECT * FROM notifications
                    WHERE user_name=? AND read_at IS NULL
                    ORDER BY id DESC LIMIT ?
                    """,
                    (user, limit),
                ).fetchall()
            else:
                rows = c.execute(
                    """
                    SELECT * FROM notifications WHERE user_name=?
                    ORDER BY id DESC LIMIT ?
                    """,
                    (user, limit),
                ).fetchall()
        return [self._notif_row(r) for r in rows]

    def unread_count(self, user: str) -> int:
        with self._conn() as c:
            n = c.execute(
                "SELECT COUNT(*) FROM notifications WHERE user_name=? AND read_at IS NULL",
                (user,),
            ).fetchone()[0]
        return int(n)

    def mark_read(self, user: str, notif_id: int | None = None) -> None:
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self._conn() as c:
            if notif_id:
                c.execute(
                    "UPDATE notifications SET read_at=? WHERE id=? AND user_name=?",
                    (now, notif_id, user),
                )
            else:
                c.execute(
                    "UPDATE notifications SET read_at=? WHERE user_name=? AND read_at IS NULL",
                    (now, user),
                )

    def todo_summary(self, user: str, pending_approve_count: int) -> dict[str, Any]:
        return {
            "unread_notifications": self.unread_count(user),
            "pending_approve": pending_approve_count,
            "badge": self.unread_count(user) + pending_approve_count,
        }

    @staticmethod
    def _appr_row(row: sqlite3.Row) -> dict[str, Any]:
        payload = {}
        try:
            payload = json.loads(row["payload_json"] or "{}")
        except Exception:  # noqa: BLE001
            payload = {}
        kind = row["kind"]
        return {
            "id": row["id"],
            "kind": kind,
            "kind_label": KIND_LABELS.get(kind, kind),
            "title": row["title"],
            "applicant": row["applicant"],
            "status": row["status"],
            "payload": payload,
            "created_at": row["created_at"],
            "updated_at": row["updated_at"],
            "decided_by": row["decided_by"],
            "decided_at": row["decided_at"],
            "decide_note": row["decide_note"] or "",
        }

    @staticmethod
    def _notif_row(row: sqlite3.Row) -> dict[str, Any]:
        return {
            "id": row["id"],
            "kind": row["kind"],
            "title": row["title"],
            "body": row["body"],
            "ref_type": row["ref_type"],
            "ref_id": row["ref_id"],
            "read": bool(row["read_at"]),
            "created_at": row["created_at"],
        }
