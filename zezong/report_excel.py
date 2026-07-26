"""按公司「工作情况汇总表」模板生成每人每日 Excel。"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Border, Font, Side

from .wechat_report_parse import PersonReport


def _find_template(reports_dir: Path) -> Path | None:
    for p in sorted(reports_dir.glob("*工作汇报*.xlsx"), reverse=True):
        return p
    return None


def write_person_report_xlsx(
    report: PersonReport,
    out_path: Path,
    *,
    template_path: Path | None = None,
    dept: str = "",
    title: str = "",
) -> Path:
    out_path.parent.mkdir(parents=True, exist_ok=True)
    rd = datetime.strptime(report.report_date, "%Y-%m-%d").date()

    if template_path and template_path.exists():
        wb = load_workbook(template_path)
        ws = wb.active
        # row2: 部门 / 姓名 / 职位 / 汇总日期
        # Based on existing template layout
        ws["D2"] = report.person_name
        if dept:
            ws["B2"] = dept
        if title:
            ws["F2"] = title
        # date often in J2
        ws["J2"] = rd
        # clear old items in C4..C15ish
        max_n = max(9, len(report.items))
        for row in range(4, 4 + max_n):
            ws.cell(row=row, column=3).value = None
            ws.cell(row=row, column=2).value = None
        for i, item in enumerate(report.items):
            r = 4 + i
            ws.cell(row=r, column=2).value = float(i + 1)
            ws.cell(row=r, column=3).value = item
        if not report.items and report.raw:
            ws.cell(row=4, column=2).value = 1.0
            ws.cell(row=4, column=3).value = report.work_content()
        wb.save(out_path)
        return out_path

    # minimal fallback sheet
    wb = Workbook()
    ws = wb.active
    ws.title = "Sheet1"
    thin = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )
    ws["A1"] = "工作情况汇总表"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = "部门："
    ws["B2"] = dept
    ws["C2"] = "姓名:"
    ws["D2"] = report.person_name
    ws["E2"] = "职位："
    ws["F2"] = title
    ws["G2"] = "汇总日期："
    ws["J2"] = rd
    ws["B3"] = "序号"
    ws["C3"] = "主要工作内容"
    ws["G3"] = "完成情况"
    ws["J3"] = "进度未完成的情况备注"
    for i, item in enumerate(report.items or [report.work_content()]):
        r = 4 + i
        ws.cell(row=r, column=2).value = i + 1
        ws.cell(row=r, column=3).value = item
        for c in range(1, 11):
            ws.cell(row=r, column=c).border = thin
            ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="center")
    wb.save(out_path)
    return out_path


def export_reports_to_hub(
    reports: list[PersonReport],
    reports_dir: str | Path,
    *,
    also_raw: str | None = None,
) -> dict[str, Any]:
    root = Path(reports_dir)
    root.mkdir(parents=True, exist_ok=True)
    template = _find_template(root)
    written: list[str] = []
    by_day: dict[str, list[PersonReport]] = {}
    for r in reports:
        by_day.setdefault(r.report_date, []).append(r)
        # 姓名工作汇报2026.7.23.xlsx
        d = datetime.strptime(r.report_date, "%Y-%m-%d").date()
        fname = f"{r.person_name}工作汇报{d.year}.{d.month}.{d.day}.xlsx"
        path = root / fname
        write_person_report_xlsx(r, path, template_path=template)
        written.append(str(path))

    if also_raw:
        raw_dir = root / "_原始粘贴"
        raw_dir.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        (raw_dir / f"paste_{stamp}.txt").write_text(also_raw, encoding="utf-8")

    # day summary index
    for day, items in by_day.items():
        day_dir = root / "群日报" / day
        day_dir.mkdir(parents=True, exist_ok=True)
        index = day_dir / "名单.txt"
        index.write_text(
            "\n".join(f"{r.person_name}\t{len(r.items)}条" for r in items) + "\n",
            encoding="utf-8",
        )
        for r in items:
            d = datetime.strptime(r.report_date, "%Y-%m-%d").date()
            fname = f"{r.person_name}工作汇报{d.year}.{d.month}.{d.day}.xlsx"
            src = root / fname
            if src.exists():
                # keep a dated copy under 群日报
                write_person_report_xlsx(r, day_dir / fname, template_path=template)

    return {
        "written": written,
        "people": len(reports),
        "days": sorted(by_day.keys()),
        "template": str(template) if template else None,
    }
