"""CsvAdapter — read sample CSV / Excel into UDM via mapping config."""

from __future__ import annotations

import csv
from datetime import datetime
from pathlib import Path
from typing import Any, Iterable

from zzgate.adapters.base import AdapterError, BaseAdapter
from zzgate.adapters.mapping import MappingConfig, apply_field_map, load_mapping_file


class CsvAdapter(BaseAdapter):
    """Excel/CSV → UDM. Suggest human confirm before upserting to zz.*."""

    adapter_type = "csv"

    def __init__(
        self,
        data_dir: Path | str,
        mapping: MappingConfig | Path | str,
    ) -> None:
        self.data_dir = Path(data_dir)
        if isinstance(mapping, MappingConfig):
            self.mapping = mapping
        else:
            self.mapping = load_mapping_file(mapping)
        if self.mapping.adapter_type not in {"csv", "excel", "xlsx"}:
            raise AdapterError(
                f"CsvAdapter expects mapping.adapter_type csv|excel|xlsx, "
                f"got {self.mapping.adapter_type!r}"
            )

    def test_connection(self) -> bool:
        if not self.data_dir.is_dir():
            return False
        # At least one configured source file must exist
        for ent in self.mapping.entities.values():
            if (self.data_dir / ent.source).is_file():
                return True
        return False

    def _read_table(self, filename: str) -> list[dict[str, Any]]:
        path = self.data_dir / filename
        if not path.is_file():
            raise AdapterError(f"source file not found: {path}")
        suffix = path.suffix.lower()
        if suffix in {".xlsx", ".xlsm"}:
            return _read_xlsx(path)
        if suffix in {".csv", ".tsv", ".txt"}:
            return _read_csv(path)
        raise AdapterError(f"unsupported file type: {path.suffix}")

    def fetch_master(self, entity: str) -> Iterable[dict[str, Any]]:
        ent = self.mapping.entities.get(entity)
        if ent is None:
            raise AdapterError(f"entity not in mapping: {entity}")
        return self._read_table(ent.source)

    def fetch_docs(self, since: datetime | None = None) -> Iterable[dict[str, Any]]:
        ent = self.mapping.entities.get("doc_header")
        if ent is None:
            return []
        rows = self._read_table(ent.source)
        if since is None:
            return rows
        since_date = since.date() if isinstance(since, datetime) else since
        out = []
        for row in rows:
            raw = row.get("biz_date") or row.get("日期") or row.get("DocDate")
            if raw is None:
                out.append(row)
                continue
            text = str(raw)[:10]
            try:
                d = datetime.strptime(text, "%Y-%m-%d").date()
            except ValueError:
                out.append(row)
                continue
            if d >= since_date:
                out.append(row)
        return out

    def map_to_udm(
        self, entity: str, rows: Iterable[dict[str, Any]]
    ) -> Iterable[dict[str, Any]]:
        ent = self.mapping.entities.get(entity)
        if ent is None:
            raise AdapterError(f"entity not in mapping: {entity}")
        for row in rows:
            mapped = apply_field_map(row, ent)
            mapped["_entity"] = entity
            mapped["_adapter"] = self.adapter_type
            yield mapped


def _read_csv(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        sample = fh.read(4096)
        fh.seek(0)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=",\t;")
        except csv.Error:
            dialect = csv.excel
        reader = csv.DictReader(fh, dialect=dialect)
        return [dict(row) for row in reader]


def _read_xlsx(path: Path) -> list[dict[str, Any]]:
    try:
        from openpyxl import load_workbook
    except ImportError as exc:
        raise AdapterError(
            "openpyxl is required to read Excel; pip install openpyxl"
        ) from exc
    wb = load_workbook(path, read_only=True, data_only=True)
    ws = wb.active
    rows_iter = ws.iter_rows(values_only=True)
    try:
        headers = next(rows_iter)
    except StopIteration:
        return []
    headers = [str(h).strip() if h is not None else "" for h in headers]
    out: list[dict[str, Any]] = []
    for values in rows_iter:
        if values is None or all(v is None or v == "" for v in values):
            continue
        row = {
            headers[i]: values[i]
            for i in range(min(len(headers), len(values)))
            if headers[i]
        }
        out.append(row)
    return out
