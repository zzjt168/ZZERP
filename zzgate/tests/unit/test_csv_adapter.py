"""CsvAdapter: sample CSV / Excel → UDM."""

from __future__ import annotations

from pathlib import Path

import pytest

from zzgate.adapters.base import assert_readonly_sql, ForbiddenWriteError
from zzgate.adapters.csv_adapter import CsvAdapter

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"
MAPPING = ROOT / "config" / "mapping.example.yaml"


def test_csv_products_to_udm() -> None:
    adapter = CsvAdapter(EXAMPLES, MAPPING)
    assert adapter.test_connection() is True
    rows = list(adapter.fetch_master("md_product"))
    assert len(rows) == 2
    udm = list(adapter.map_to_udm("md_product", rows))
    assert udm[0]["sku_code"] == "SKU-1001"
    assert udm[0]["list_price_fen"] == 150
    assert udm[0]["_entity"] == "md_product"


def test_csv_partners_and_docs() -> None:
    adapter = CsvAdapter(EXAMPLES, MAPPING)
    partners = list(adapter.map_to_udm("md_partner", adapter.fetch_master("md_partner")))
    assert partners[0]["partner_role"] == "customer"
    docs = list(adapter.map_to_udm("doc_header", adapter.fetch_docs()))
    assert docs[0]["doc_type"] == "sale_out"
    assert docs[0]["total_amount_fen"] == 15000


def test_xlsx_products(tmp_path: Path) -> None:
    from openpyxl import Workbook

    xlsx = tmp_path / "sample_products.xlsx"
    wb = Workbook()
    ws = wb.active
    ws.append(["货号", "品名", "条码", "单位", "零售价", "成本价"])
    ws.append(["SKU-X001", "螺栓", "1", "pcs", 2.0, 1.1])
    wb.save(xlsx)

    # mapping points to csv names; build a tiny mapping for xlsx filename
    from zzgate.adapters.mapping import load_mapping_dict

    mapping = load_mapping_dict(
        {
            "adapter_type": "excel",
            "version": 1,
            "entities": {
                "md_product": {
                    "source": "sample_products.xlsx",
                    "fields": {
                        "sku_code": "货号",
                        "name": "品名",
                        "list_price_fen": {"source": "零售价", "transform": "yuan_to_fen"},
                    },
                }
            },
        }
    )
    adapter = CsvAdapter(tmp_path, mapping)
    udm = list(adapter.map_to_udm("md_product", adapter.fetch_master("md_product")))
    assert udm[0]["sku_code"] == "SKU-X001"
    assert udm[0]["list_price_fen"] == 200


def test_readonly_sql_guard() -> None:
    assert_readonly_sql("SELECT * FROM Ptype")
    with pytest.raises(ForbiddenWriteError):
        assert_readonly_sql("DELETE FROM Ptype")
    with pytest.raises(ForbiddenWriteError):
        assert_readonly_sql("EXEC sp_help")
