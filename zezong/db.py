from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from datetime import date, datetime
from pathlib import Path
from typing import Any, Iterator


SCHEMA = """
CREATE TABLE IF NOT EXISTS reports (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  report_date TEXT NOT NULL,
  person_name TEXT NOT NULL,
  work_content TEXT NOT NULL,
  hours REAL NOT NULL DEFAULT 0,
  output_count REAL NOT NULL DEFAULT 0,
  quality_hint REAL NOT NULL DEFAULT 0.7,
  raw_excerpt TEXT,
  created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS daily_scores (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  report_date TEXT NOT NULL,
  person_name TEXT NOT NULL,
  efficiency REAL NOT NULL,
  score REAL NOT NULL,
  bonus_suggest REAL NOT NULL DEFAULT 0,
  risk_level TEXT NOT NULL DEFAULT 'normal',
  advice TEXT,
  UNIQUE(report_date, person_name)
);

CREATE INDEX IF NOT EXISTS idx_reports_date ON reports(report_date);
CREATE INDEX IF NOT EXISTS idx_reports_person ON reports(person_name);

CREATE TABLE IF NOT EXISTS salaries (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  period TEXT NOT NULL,
  person_name TEXT NOT NULL,
  dept TEXT,
  title TEXT,
  base_salary REAL NOT NULL DEFAULT 0,
  position_salary REAL NOT NULL DEFAULT 0,
  allowance REAL NOT NULL DEFAULT 0,
  social_company REAL NOT NULL DEFAULT 0,
  social_personal REAL NOT NULL DEFAULT 0,
  tax REAL NOT NULL DEFAULT 0,
  other_amt REAL NOT NULL DEFAULT 0,
  gross_pay REAL NOT NULL DEFAULT 0,
  net_pay REAL NOT NULL DEFAULT 0,
  month_cost REAL NOT NULL DEFAULT 0,
  bonus_paid REAL NOT NULL DEFAULT 0,
  aliases TEXT,
  source_file TEXT,
  updated_at TEXT NOT NULL,
  UNIQUE(period, person_name)
);

CREATE INDEX IF NOT EXISTS idx_salaries_period ON salaries(period);

CREATE TABLE IF NOT EXISTS sales_contrib (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  period TEXT NOT NULL,
  person_name TEXT NOT NULL,
  pen_name TEXT,
  rank_no INTEGER NOT NULL DEFAULT 0,
  gross_profit REAL NOT NULL DEFAULT 0,
  margin_pct REAL NOT NULL DEFAULT 0,
  source_file TEXT,
  updated_at TEXT NOT NULL,
  UNIQUE(period, person_name)
);

CREATE INDEX IF NOT EXISTS idx_sales_contrib_period ON sales_contrib(period);
"""


class Database:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as conn:
            conn.executescript(SCHEMA)
            self._ensure_salary_columns(conn)

    def _ensure_salary_columns(self, conn: sqlite3.Connection) -> None:
        cols = {r[1] for r in conn.execute("PRAGMA table_info(salaries)").fetchall()}
        alters = []
        if "month_cost" not in cols:
            alters.append("ALTER TABLE salaries ADD COLUMN month_cost REAL NOT NULL DEFAULT 0")
        if "bonus_paid" not in cols:
            alters.append("ALTER TABLE salaries ADD COLUMN bonus_paid REAL NOT NULL DEFAULT 0")
        if "aliases" not in cols:
            alters.append("ALTER TABLE salaries ADD COLUMN aliases TEXT")
        for sql in alters:
            conn.execute(sql)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def insert_reports(self, report_date: str, rows: list[dict[str, Any]]) -> int:
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            # replace same-day same-person rows for re-analysis
            for r in rows:
                conn.execute(
                    "DELETE FROM reports WHERE report_date=? AND person_name=?",
                    (report_date, r["person_name"]),
                )
            conn.executemany(
                """
                INSERT INTO reports
                (report_date, person_name, work_content, hours, output_count, quality_hint, raw_excerpt, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                [
                    (
                        report_date,
                        r["person_name"],
                        r["work_content"],
                        float(r.get("hours") or 0),
                        float(r.get("output_count") or 0),
                        float(r.get("quality_hint") or 0.7),
                        r.get("raw_excerpt") or "",
                        now,
                    )
                    for r in rows
                ],
            )
            return len(rows)

    def upsert_scores(self, report_date: str, scores: list[dict[str, Any]]) -> None:
        with self.connect() as conn:
            for s in scores:
                conn.execute(
                    """
                    INSERT INTO daily_scores
                    (report_date, person_name, efficiency, score, bonus_suggest, risk_level, advice)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(report_date, person_name) DO UPDATE SET
                      efficiency=excluded.efficiency,
                      score=excluded.score,
                      bonus_suggest=excluded.bonus_suggest,
                      risk_level=excluded.risk_level,
                      advice=excluded.advice
                    """,
                    (
                        report_date,
                        s["person_name"],
                        s["efficiency"],
                        s["score"],
                        s["bonus_suggest"],
                        s["risk_level"],
                        s.get("advice") or "",
                    ),
                )

    def list_scores(self, report_date: str | None = None) -> list[sqlite3.Row]:
        with self.connect() as conn:
            if report_date:
                cur = conn.execute(
                    "SELECT * FROM daily_scores WHERE report_date=? ORDER BY score DESC",
                    (report_date,),
                )
            else:
                cur = conn.execute(
                    "SELECT * FROM daily_scores ORDER BY report_date DESC, score DESC LIMIT 200"
                )
            return list(cur.fetchall())

    def person_history(self, person_name: str, limit: int = 30) -> list[sqlite3.Row]:
        with self.connect() as conn:
            cur = conn.execute(
                """
                SELECT * FROM daily_scores
                WHERE person_name=?
                ORDER BY report_date DESC
                LIMIT ?
                """,
                (person_name, limit),
            )
            return list(cur.fetchall())

    def list_reports(self, report_date: str) -> list[sqlite3.Row]:
        with self.connect() as conn:
            cur = conn.execute(
                "SELECT * FROM reports WHERE report_date=? ORDER BY person_name",
                (report_date,),
            )
            return list(cur.fetchall())

    @staticmethod
    def _aliases_text(r: dict[str, Any]) -> str:
        raw = r.get("aliases")
        if raw is None:
            cards = r.get("card_names") or []
            names = [r.get("person_name") or "", *cards]
            return ",".join(str(x).strip() for x in names if str(x).strip())
        if isinstance(raw, str):
            return raw
        return ",".join(str(x).strip() for x in raw if str(x).strip())

    def upsert_salaries(self, period: str, rows: list[dict[str, Any]], source_file: str = "") -> int:
        """按业绩统计人写入/更新一期薪资（一人一行，aliases 含发卡户名）。"""
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            for r in rows:
                conn.execute(
                    """
                    INSERT INTO salaries
                    (period, person_name, dept, title, base_salary, position_salary, allowance,
                     social_company, social_personal, tax, other_amt, gross_pay, net_pay,
                     month_cost, bonus_paid, aliases, source_file, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(period, person_name) DO UPDATE SET
                      dept=excluded.dept,
                      title=excluded.title,
                      base_salary=excluded.base_salary,
                      position_salary=excluded.position_salary,
                      allowance=excluded.allowance,
                      social_company=excluded.social_company,
                      social_personal=excluded.social_personal,
                      tax=excluded.tax,
                      other_amt=excluded.other_amt,
                      gross_pay=excluded.gross_pay,
                      net_pay=excluded.net_pay,
                      month_cost=excluded.month_cost,
                      bonus_paid=excluded.bonus_paid,
                      aliases=excluded.aliases,
                      source_file=excluded.source_file,
                      updated_at=excluded.updated_at
                    """,
                    (
                        period,
                        r["person_name"],
                        r.get("dept") or "",
                        r.get("title") or "",
                        float(r.get("base_salary") or 0),
                        float(r.get("position_salary") or 0),
                        float(r.get("allowance") or 0),
                        float(r.get("social_company") or 0),
                        float(r.get("social_personal") or 0),
                        float(r.get("tax") or 0),
                        float(r.get("other") or r.get("other_amt") or 0),
                        float(r.get("gross_pay") or 0),
                        float(r.get("net_pay") or 0),
                        float(r.get("month_cost") or 0),
                        float(r.get("bonus_paid") or 0),
                        self._aliases_text(r),
                        source_file,
                        now,
                    ),
                )
            return len(rows)

    def replace_salaries_period(self, period: str, rows: list[dict[str, Any]], source_file: str = "") -> int:
        """整期替换：先清空该账期再写入（用于按业绩统计人重算后覆盖旧卡号行）。"""
        with self.connect() as conn:
            conn.execute("DELETE FROM salaries WHERE period=?", (period,))
        return self.upsert_salaries(period, rows, source_file=source_file)

    def get_salaries(self, period: str) -> list[sqlite3.Row]:
        with self.connect() as conn:
            cur = conn.execute(
                "SELECT * FROM salaries WHERE period=? ORDER BY person_name",
                (period,),
            )
            return list(cur.fetchall())

    def salary_map(self, period: str) -> dict[str, sqlite3.Row]:
        m: dict[str, sqlite3.Row] = {}
        for r in self.get_salaries(period):
            m[r["person_name"]] = r
            aliases = (r["aliases"] or "") if "aliases" in r.keys() else ""
            for a in str(aliases).split(","):
                a = a.strip()
                if a:
                    m[a] = r
        return m

    def replace_sales_contrib(self, period: str, rows: list[dict[str, Any]], source_file: str = "") -> int:
        """整期替换销售贡献（一人一行，已映射到真名）。"""
        now = datetime.now().isoformat(timespec="seconds")
        with self.connect() as conn:
            conn.execute("DELETE FROM sales_contrib WHERE period=?", (period,))
            for r in rows:
                conn.execute(
                    """
                    INSERT INTO sales_contrib
                    (period, person_name, pen_name, rank_no, gross_profit, margin_pct, source_file, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        period,
                        r["person_name"],
                        r.get("pen_name") or "",
                        int(r.get("rank") or 0),
                        float(r.get("gross_profit") or 0),
                        float(r.get("margin_pct") or 0),
                        source_file,
                        now,
                    ),
                )
            return len(rows)

    def get_sales_contrib(self, period: str) -> list[sqlite3.Row]:
        with self.connect() as conn:
            cur = conn.execute(
                "SELECT * FROM sales_contrib WHERE period=? ORDER BY gross_profit DESC",
                (period,),
            )
            return list(cur.fetchall())

