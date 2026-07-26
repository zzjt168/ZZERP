"""吸收「泽众人效管理系统」目录下的薪资与汇报。"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import load_config
from .db import Database
from .rb_salary_book import parse_rb_salary_book


def absorb_hub(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or load_config()
    hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
    salary_dir = hub / "薪资"
    report_dir = hub / "工作汇报"
    db = Database(cfg["database_path"])

    summary: dict[str, Any] = {
        "hub": str(hub),
        "salary_files": [],
        "periods": {},
        "report_files": [],
        "wechat_harvest": {},
    }

    # 先捞微信附件里的工作汇报文件
    try:
        from .wechat_harvest import harvest_wechat_report_files

        summary["wechat_harvest"] = harvest_wechat_report_files(
            report_dir,
            state_path=hub / "_系统" / "wechat_harvest_state.json",
        )
    except Exception as e:  # noqa: BLE001
        summary["wechat_harvest"] = {"errors": [str(e)]}

    # salary workbooks：多本劳务表先按账期合并，再整期写入（包装部可与总表并存）
    merged: dict[str, dict[str, dict[str, Any]]] = {}
    for path in sorted(salary_dir.glob("*.xlsx")):
        try:
            book = parse_rb_salary_book(path)
        except Exception as e:  # noqa: BLE001
            summary.setdefault("salary_errors", []).append({"file": path.name, "error": str(e)})
            continue
        file_info = {"file": path.name, "periods": {}, "merged": True}
        for period, rows in book.items():
            bucket = merged.setdefault(period, {})
            added = 0
            for r in rows:
                name = str(r.get("person_name") or "").strip()
                if not name:
                    continue
                prev = bucket.get(name)
                if prev is None:
                    bucket[name] = r
                    added += 1
                else:
                    # 同名：保留用工成本更高的一条（避免空行盖掉实数）
                    if float(r.get("month_cost") or 0) > float(prev.get("month_cost") or 0):
                        bucket[name] = r
                    added += 1
            file_info["periods"][period] = added
        summary["salary_files"].append(file_info)

    for period, people in sorted(merged.items()):
        rows = list(people.values())
        n = db.replace_salaries_period(period, rows, source_file="merged")
        summary["periods"][period] = n

    # also plain csv/xlsx generic later via salary_import
    from .salary_import import load_salary_file

    for path in sorted(list(salary_dir.glob("*.csv")) + list(salary_dir.glob("*.xlsx"))):
        # skip 已按劳务明细口径解析过的表
        if path.suffix.lower() == ".xlsx":
            if "劳务明细" in path.name or "包装部" in path.name:
                continue
            # 若能被劳务表头识别，也跳过，避免二次导入
            try:
                parse_rb_salary_book(path)
                continue
            except Exception:  # noqa: BLE001
                pass
        try:
            rows = load_salary_file(path, cfg)
        except Exception as e:  # noqa: BLE001
            summary.setdefault("salary_errors", []).append({"file": path.name, "error": str(e)})
            continue
        # period from filename
        import re

        m = re.search(r"(20\d{2})[-_.年]?(\d{1,2})", path.name)
        if m:
            period = f"{int(m.group(1)):04d}-{int(m.group(2)):02d}"
        else:
            period = "unknown"
        if period == "unknown":
            continue
        n = db.upsert_salaries(period, rows, source_file=path.name)
        summary["periods"][period] = summary["periods"].get(period, 0) + n
        summary["salary_files"].append({"file": path.name, "periods": {period: n}})

    if report_dir.exists():
        for path in sorted(report_dir.rglob("*")):
            if not path.is_file():
                continue
            if path.name.startswith("."):
                continue
            if path.suffix.lower() in {".txt", ".md", ".csv", ".docx", ".doc", ".xlsx", ".xls", ".pdf"}:
                try:
                    summary["report_files"].append(str(path.relative_to(hub)))
                except ValueError:
                    summary["report_files"].append(str(path))

    # 销售贡献（笔名已映射）
    try:
        from .sales_contrib import absorb_sales_hub

        summary["sales"] = absorb_sales_hub(cfg)
    except Exception as e:  # noqa: BLE001
        summary["sales"] = {"errors": [str(e)]}

    out = hub / "_系统" / "last_absorb.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    s = absorb_hub()
    print(json.dumps(s, ensure_ascii=False, indent=2))
