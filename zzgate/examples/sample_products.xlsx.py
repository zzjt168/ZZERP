"""Generate examples/sample_products.xlsx (run once when openpyxl available).

  python examples/sample_products.xlsx.py
"""

from __future__ import annotations

from pathlib import Path

from openpyxl import Workbook

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "sample_products.xlsx"


def main() -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "products"
    ws.append(["货号", "品名", "条码", "单位", "零售价", "成本价"])
    ws.append(["SKU-X001", "Excel示例螺栓", "690000000101", "pcs", 2.0, 1.1])
    ws.append(["SKU-X002", "Excel示例螺母", "690000000102", "pcs", 0.8, 0.3])
    wb.save(OUT)
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()
