"""GjpSqlServerAdapter — 管家婆 SQL Server 只读适配（Sprint 2.1）。

【必须】仅 SELECT；禁止 INSERT/UPDATE/DELETE/EXEC。
无真实客户库时用 mock/fixture；禁止把真实连接串写进仓库。
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable, Protocol

from zzgate.adapters.base import AdapterError, BaseAdapter, assert_readonly_sql
from zzgate.adapters.mapping import MappingConfig, apply_field_map, load_mapping_file
from zzgate.services.cleanse import cleanse_batch

DEFAULT_PAGE_SIZE = 5000
MAX_PAGE_SIZE = 5000
DEFAULT_TIMEOUT_SECONDS = 30
WATERMARK_OVERLAP_MINUTES = 5


class SqlExecutor(Protocol):
    """可注入的只读执行器（真实 pyodbc 或 mock）。"""

    def execute(
        self, sql: str, params: tuple[Any, ...] | None = None
    ) -> list[dict[str, Any]]:
        ...

    def close(self) -> None:
        ...


@dataclass
class MockTablePage:
    rows: list[dict[str, Any]]


class MockSqlExecutor:
    """Fixture 驱动的内存「SQL Server」——仅支持简单 SELECT 探测与分页取数。"""

    def __init__(self, tables: dict[str, list[dict[str, Any]]]) -> None:
        self.tables = {k: list(v) for k, v in tables.items()}
        self.closed = False
        self.statements: list[str] = []

    def execute(
        self, sql: str, params: tuple[Any, ...] | None = None
    ) -> list[dict[str, Any]]:
        assert_readonly_sql(sql)
        self.statements.append(sql)
        text = " ".join(sql.split()).upper()
        # SELECT 1 / connectivity probe
        if text in {"SELECT 1", "SELECT 1 AS OK"} or text.startswith("SELECT 1 "):
            return [{"ok": 1}]
        # Mock recognises: SELECT * FROM {table} ORDER BY ... OFFSET n ROWS FETCH NEXT m
        table = _extract_table_name(sql)
        if table is None or table not in self.tables:
            raise AdapterError(f"mock table not found for SQL: {sql[:160]!r}")
        rows = self.tables[table]
        offset, limit = _extract_offset_fetch(sql)
        if params:
            # optional since filter via params[0] as ISO watermark string
            since = params[0]
            if since is not None:
                rows = [r for r in rows if _row_after_since(r, since)]
        return rows[offset : offset + limit]

    def close(self) -> None:
        self.closed = True


def _extract_table_name(sql: str) -> str | None:
    """Very small parser for mock SELECT … FROM <table> …"""
    import re

    m = re.search(r"\bFROM\s+([A-Za-z0-9_\.\[\]]+)", sql, re.IGNORECASE)
    if not m:
        return None
    name = m.group(1).strip("[]")
    if "." in name:
        name = name.split(".")[-1]
    return name


def _extract_offset_fetch(sql: str) -> tuple[int, int]:
    import re

    offset = 0
    limit = MAX_PAGE_SIZE
    m_off = re.search(r"OFFSET\s+(\d+)\s+ROWS", sql, re.IGNORECASE)
    if m_off:
        offset = int(m_off.group(1))
    m_lim = re.search(r"FETCH\s+(?:NEXT|FIRST)\s+(\d+)\s+ROWS", sql, re.IGNORECASE)
    if m_lim:
        limit = min(int(m_lim.group(1)), MAX_PAGE_SIZE)
    return offset, limit


def _row_after_since(row: dict[str, Any], since: Any) -> bool:
    raw = row.get("date") or row.get("biz_date") or row.get("updated_at")
    if raw is None:
        return True
    try:
        if isinstance(since, datetime):
            since_dt = since
        else:
            since_dt = datetime.fromisoformat(str(since).replace("Z", "+00:00"))
        text = str(raw)
        if "T" in text or " " in text:
            row_dt = datetime.fromisoformat(text.replace("Z", "+00:00")[:19])
        else:
            row_dt = datetime.strptime(text[:10].replace("/", "-"), "%Y-%m-%d")
        return row_dt >= since_dt.replace(tzinfo=None)
    except (TypeError, ValueError):
        return True


def load_mock_fixture(path: Path | str) -> dict[str, list[dict[str, Any]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise AdapterError("mock fixture root must be object")
    tables = data.get("tables") or data
    if not isinstance(tables, dict):
        raise AdapterError("mock fixture.tables must be object")
    out: dict[str, list[dict[str, Any]]] = {}
    for name, rows in tables.items():
        if name.startswith("_"):
            continue
        if not isinstance(rows, list):
            raise AdapterError(f"mock table {name} must be list of rows")
        out[str(name)] = [dict(r) for r in rows]
    return out


class GjpSqlServerAdapter(BaseAdapter):
    """管家婆 SQL Server 旁路只读适配器。"""

    adapter_type = "gjp"

    def __init__(
        self,
        mapping: MappingConfig | Path | str,
        *,
        executor: SqlExecutor | None = None,
        mock_fixture: Path | str | None = None,
        dsn: str | None = None,
        page_size: int = DEFAULT_PAGE_SIZE,
        timeout_seconds: int = DEFAULT_TIMEOUT_SECONDS,
        amount_fields_yuan: Iterable[str] | None = None,
    ) -> None:
        if isinstance(mapping, MappingConfig):
            self.mapping = mapping
        else:
            self.mapping = load_mapping_file(mapping)
        if self.mapping.adapter_type not in {"gjp", "gjp_sqlserver", "sqlserver"}:
            raise AdapterError(
                f"GjpSqlServerAdapter expects mapping.adapter_type gjp|gjp_sqlserver|sqlserver, "
                f"got {self.mapping.adapter_type!r}"
            )

        if page_size < 1 or page_size > MAX_PAGE_SIZE:
            raise AdapterError(f"page_size must be 1..{MAX_PAGE_SIZE}, got {page_size}")
        self.page_size = page_size
        self.timeout_seconds = timeout_seconds
        self.amount_fields_yuan = tuple(amount_fields_yuan or ("total_amount_fen", "list_price_fen", "unit_cost_fen"))
        self._owns_executor = False

        if executor is not None:
            self.executor = executor
        elif mock_fixture is not None:
            self.executor = MockSqlExecutor(load_mock_fixture(mock_fixture))
            self._owns_executor = True
        elif dsn:
            # 真实连接：可选依赖，超时 30s；DSN 仅运行时注入，禁止入库
            self.executor = _connect_pyodbc(dsn, timeout_seconds=timeout_seconds)
            self._owns_executor = True
        else:
            raise AdapterError(
                "provide executor=, mock_fixture=, or dsn= (dsn must not be committed)"
            )

    def close(self) -> None:
        if self._owns_executor:
            self.executor.close()

    def test_connection(self) -> bool:
        deadline = time.monotonic() + self.timeout_seconds
        sql = assert_readonly_sql("SELECT 1 AS ok")
        rows = self._execute_with_timeout(sql, deadline=deadline)
        return bool(rows)

    def fetch_master(self, entity: str) -> Iterable[dict[str, Any]]:
        ent = self.mapping.entities.get(entity)
        if ent is None:
            raise AdapterError(f"entity not in mapping: {entity}")
        yield from self._paginated_select(ent.source, order_by=_default_order(entity))

    def fetch_docs(self, since: datetime | None = None) -> Iterable[dict[str, Any]]:
        ent = self.mapping.entities.get("doc_header")
        if ent is None:
            return
        # 水位 −5 分钟重叠（增量幂等）
        since_param: datetime | None = since
        if since is not None:
            from datetime import timedelta

            since_param = since - timedelta(minutes=WATERMARK_OVERLAP_MINUTES)
        yield from self._paginated_select(
            ent.source,
            order_by="date",
            since=since_param,
            since_column="date",
        )

    def map_to_udm(
        self, entity: str, rows: Iterable[dict[str, Any]]
    ) -> Iterable[dict[str, Any]]:
        """字段映射 + 七条清洗；拒绝行以 `_reject` 标记（供死信），不抛崩整批。"""
        ent = self.mapping.entities.get(entity)
        if ent is None:
            raise AdapterError(f"entity not in mapping: {entity}")
        mapped = []
        for row in rows:
            item = apply_field_map(row, ent)
            item["_entity"] = entity
            item["_adapter"] = self.adapter_type
            item["_source_ref"] = _source_ref(entity, row, item)
            mapped.append(item)

        good, rejected, counters = cleanse_batch(
            entity,
            mapped,
            amount_fields_yuan=self.amount_fields_yuan,
        )
        for row in good:
            row["_quality"] = counters.as_dict()
            yield row
        for raw, exc in rejected:
            bad = dict(raw)
            bad["_reject"] = {"code": exc.code, "message": exc.message}
            bad["_quality"] = counters.as_dict()
            yield bad

    def _paginated_select(
        self,
        table: str,
        *,
        order_by: str,
        since: datetime | None = None,
        since_column: str | None = None,
    ) -> Iterable[dict[str, Any]]:
        if not table or not table.replace("_", "").isalnum():
            # allow schema.table
            safe = table.replace("[", "").replace("]", "").replace(".", "")
            if not safe.replace("_", "").isalnum():
                raise AdapterError(f"unsafe table name: {table!r}")

        offset = 0
        deadline = time.monotonic() + self.timeout_seconds
        while True:
            if time.monotonic() > deadline:
                raise AdapterError(
                    f"fetch timed out after {self.timeout_seconds}s (page offset={offset})"
                )
            where = ""
            params: tuple[Any, ...] | None = None
            if since is not None and since_column:
                # 参数化水位；mock 与真实驱动均可
                where = f" WHERE [{since_column}] >= ?"
                params = (since.isoformat(),)
            sql = (
                f"SELECT * FROM [{table}]{where} "
                f"ORDER BY [{order_by}] "
                f"OFFSET {offset} ROWS FETCH NEXT {self.page_size} ROWS ONLY"
            )
            assert_readonly_sql(sql)
            batch = self._execute_with_timeout(sql, params=params, deadline=deadline)
            if not batch:
                break
            if len(batch) > MAX_PAGE_SIZE:
                raise AdapterError(
                    f"driver returned {len(batch)} rows > max page {MAX_PAGE_SIZE}"
                )
            yield from batch
            if len(batch) < self.page_size:
                break
            offset += self.page_size

    def _execute_with_timeout(
        self,
        sql: str,
        *,
        params: tuple[Any, ...] | None = None,
        deadline: float,
    ) -> list[dict[str, Any]]:
        if time.monotonic() > deadline:
            raise AdapterError(f"operation timed out after {self.timeout_seconds}s")
        assert_readonly_sql(sql)
        return self.executor.execute(sql, params)


def _default_order(entity: str) -> str:
    return {
        "md_product": "typeid",
        "md_partner": "typeid",
        "doc_header": "vchcode",
    }.get(entity, "1")


def _source_ref(entity: str, raw: dict[str, Any], mapped: dict[str, Any]) -> str:
    if entity == "doc_header":
        return str(raw.get("vchcode") or mapped.get("doc_no") or "")
    if entity == "md_product":
        return str(raw.get("typeid") or mapped.get("sku_code") or "")
    if entity == "md_partner":
        return str(raw.get("typeid") or mapped.get("partner_code") or "")
    return str(mapped.get("sku_code") or mapped.get("partner_code") or mapped.get("doc_no") or "")


def _connect_pyodbc(dsn: str, *, timeout_seconds: int) -> SqlExecutor:
    try:
        import pyodbc  # type: ignore
    except ImportError as exc:
        raise AdapterError(
            "pyodbc is required for live SQL Server; use mock_fixture= in tests"
        ) from exc

    class _PyodbcExecutor:
        def __init__(self) -> None:
            # Login timeout；禁止在异常信息中回显完整 DSN
            self._conn = pyodbc.connect(dsn, timeout=timeout_seconds)
            self._conn.timeout = timeout_seconds

        def execute(
            self, sql: str, params: tuple[Any, ...] | None = None
        ) -> list[dict[str, Any]]:
            assert_readonly_sql(sql)
            cur = self._conn.cursor()
            try:
                if params:
                    cur.execute(sql, params)
                else:
                    cur.execute(sql)
                if cur.description is None:
                    return []
                cols = [c[0] for c in cur.description]
                return [dict(zip(cols, row, strict=False)) for row in cur.fetchall()]
            finally:
                cur.close()

        def close(self) -> None:
            self._conn.close()

    return _PyodbcExecutor()
