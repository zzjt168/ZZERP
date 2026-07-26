"""仪表盘：按企微薪资表明细风格展示全员待遇结构。"""
from __future__ import annotations

import json
import re
from datetime import date
from pathlib import Path
from typing import Any

from openpyxl import load_workbook
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QBrush, QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QAbstractItemView,
    QFileDialog,
    QMessageBox,
)

from .payroll_calendar import build_payroll_meta, format_period, period_label_zh


# 对标企微工资表：业绩统计人 + 用工成本/社保/多卡实发 + 建议结构
DASH_HEADERS = [
    "序号",
    "姓名(业绩统计人)",
    "部门",
    "工资所属月",
    "建议发薪日",
    "是否汇报",
    "人效分",
    "等级",
    "固定底薪",
    "绩效奖金",
    "全勤奖",
    "岗位补贴",
    "特殊贡献",
    "建议合计",
    "毛利25%额度",
    "销售毛利",
    "任职岗位",
    "用工成本",
    "上缴社保",
    "多卡实发合计",
    "发卡户名",
    "风险",
    "待遇建议",
]


def list_available_periods(hub: Path) -> list[str]:
    """已有工资建议/统筹结果的账期，新→旧。"""
    root = hub / "人效产出"
    if not root.exists():
        return []
    found: set[str] = set()
    for p in root.glob("*"):
        if p.is_dir() and re.fullmatch(r"20\d{2}-\d{2}", p.name):
            if any(
                (p / n).exists()
                for n in (
                    f"工资建议_{p.name}.xlsx",
                    f"全公司人效统筹_{p.name}.xlsx",
                    f"人效奖金建议_{p.name}.xlsx",
                    "发薪元数据.json",
                )
            ):
                found.add(p.name)
        elif p.is_file() and p.suffix.lower() == ".xlsx":
            m = re.search(r"(20\d{2}-\d{2})", p.stem)
            if m:
                found.add(m.group(1))
    # 销售贡献已入库、但尚未出工资建议的月份，也进下拉（方便预选）
    sales = hub / "销售贡献"
    if sales.exists():
        for p in sales.glob("????-??.json"):
            found.add(p.stem)
    return sorted(found, reverse=True)


def load_period_meta(hub: Path, period: str, cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    """优先读发薪元数据.json，否则按日历推算。"""
    meta_path = hub / "人效产出" / period / "发薪元数据.json"
    if meta_path.exists():
        try:
            data = json.loads(meta_path.read_text(encoding="utf-8"))
            if data.get("wage_period"):
                return data
        except Exception:  # noqa: BLE001
            pass
    return build_payroll_meta(period, cfg)


def latest_company_xlsx(hub: Path, period: str | None = None) -> Path | None:
    root = hub / "人效产出"
    if not root.exists():
        return None
    if period:
        for name in (
            f"工资建议_{period}.xlsx",
            f"全公司人效统筹_{period}.xlsx",
            f"人效奖金建议_{period}.xlsx",
        ):
            p = root / period / name
            if p.exists():
                return p
        return None
    periods = list_available_periods(hub)
    for per in periods:
        path = latest_company_xlsx(hub, per)
        if path:
            return path
    cands = sorted(
        list(root.glob("*/工资建议_*.xlsx")) + list(root.glob("*/全公司人效统筹_*.xlsx")),
        key=lambda x: x.stat().st_mtime,
        reverse=True,
    )
    return cands[0] if cands else None


def load_dashboard_rows(xlsx_path: Path) -> list[dict[str, Any]]:
    wb = load_workbook(xlsx_path, data_only=True)
    if "工资建议" in wb.sheetnames:
        ws = wb["工资建议"]
    elif "全员人效待遇" in wb.sheetnames:
        ws = wb["全员人效待遇"]
    else:
        ws = wb.active
    # find header row
    header_row = 4
    for i, row in enumerate(ws.iter_rows(min_row=1, max_row=8, values_only=True), 1):
        vals = [str(c or "") for c in row]
        if any("姓名" in str(c or "") for c in row) and ("建议合计" in vals or "固定底薪" in vals):
            header_row = i
            break
    headers = [str(c or "").strip() for c in next(ws.iter_rows(min_row=header_row, max_row=header_row, values_only=True))]
    idx = {h: i for i, h in enumerate(headers) if h}
    if "姓名" not in idx:
        for h, i in idx.items():
            if h.startswith("姓名"):
                idx["姓名"] = i
                break

    def cell(row: tuple[Any, ...], *names: str, default: Any = "") -> Any:
        for n in names:
            if n in idx and idx[n] < len(row):
                v = row[idx[n]]
                return default if v is None else v
        return default

    rows: list[dict[str, Any]] = []
    try:
        from .roles import is_excluded_person
    except Exception:  # noqa: BLE001
        def is_excluded_person(person_name: str) -> bool:  # type: ignore[misc]
            return False

    for row in ws.iter_rows(min_row=header_row + 1, values_only=True):
        name = cell(row, "姓名(业绩统计人)", "姓名")
        if not name:
            continue
        if is_excluded_person(str(name)):
            continue
        rows.append(
            {
                "rank": cell(row, "排名", "序号", default=len(rows) + 1),
                "person_name": str(name),
                "dept": str(cell(row, "部门") or ""),
                "wage_period": str(cell(row, "工资所属月") or ""),
                "pay_date": str(cell(row, "建议发薪日") or ""),
                "reported": str(cell(row, "是否汇报") or ""),
                "score": float(cell(row, "人效分", default=0) or 0),
                "grade": str(cell(row, "等级") or ""),
                "fixed_base": float(cell(row, "固定底薪", default=0) or 0),
                "perf_bonus": float(cell(row, "绩效奖金", default=0) or 0),
                "attendance_bonus": float(cell(row, "全勤奖", default=0) or 0),
                "post_allowance": float(cell(row, "岗位补贴", default=0) or 0),
                "special_bonus": float(cell(row, "特殊贡献奖", "特殊贡献", default=0) or 0),
                "suggested_total": float(cell(row, "建议合计", default=0) or 0),
                "sales_pay_cap": float(cell(row, "毛利25%额度", default=0) or 0),
                "sales_gross_profit": float(cell(row, "销售毛利", default=0) or 0),
                "role_titles": str(cell(row, "任职岗位") or ""),
                "hist_cost": float(cell(row, "用工成本", "历史月成本", default=0) or 0),
                "hist_social": float(cell(row, "上缴社保", default=0) or 0),
                "hist_payout": float(cell(row, "多卡实发合计", default=0) or 0),
                "card_names": str(cell(row, "发卡户名", "卡号明细") or ""),
                "risk": str(cell(row, "风险") or ""),
                "advice": str(cell(row, "待遇建议") or ""),
            }
        )
    return rows


class DashboardPage(QWidget):
    """全员薪资结构仪表盘（企微表风格）。"""

    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.rows: list[dict[str, Any]] = []
        self.xlsx_path: Path | None = None
        self.selected_period: str | None = None
        self.period_meta: dict[str, Any] = {}
        self._period_changing = False

        root = QVBoxLayout(self)

        title = QLabel("全员薪资结构仪表盘")
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        root.addWidget(title)

        # 账期选择：年 / 月
        period_bar = QHBoxLayout()
        period_bar.addWidget(QLabel("查看账期"))
        self.year_combo = QComboBox()
        self.year_combo.setMinimumWidth(90)
        self.month_combo = QComboBox()
        self.month_combo.setMinimumWidth(80)
        for m in range(1, 13):
            self.month_combo.addItem(f"{m}月", m)
        self.period_combo = QComboBox()  # 快捷：已有数据的月份
        self.period_combo.setMinimumWidth(200)
        self.period_combo.setToolTip("只列资料库里已有结果或已录销售毛利的月份")
        period_bar.addWidget(self.year_combo)
        period_bar.addWidget(self.month_combo)
        period_bar.addWidget(QLabel("快捷"))
        period_bar.addWidget(self.period_combo)
        self.load_period_btn = QPushButton("加载该月")
        self.load_period_btn.clicked.connect(self.reload_from_selectors)
        period_bar.addWidget(self.load_period_btn)
        period_bar.addStretch(1)
        root.addLayout(period_bar)

        self.year_combo.currentIndexChanged.connect(self._on_year_month_changed)
        self.month_combo.currentIndexChanged.connect(self._on_year_month_changed)
        self.period_combo.currentIndexChanged.connect(self._on_period_shortcut)

        # 发薪节奏醒目标签（对标桌面 Excel 表头）
        self.meta_banner = QLabel("工资所属月 — · 建议发薪日 — · 销售毛利月 —")
        self.meta_banner.setWordWrap(True)
        self.meta_banner.setStyleSheet(
            "QLabel {"
            " background: #EFF6FF; color: #1E3A8A; border: 1px solid #BFDBFE;"
            " border-radius: 8px; padding: 10px 14px; font-size: 14px; font-weight: 600;"
            "}"
        )
        root.addWidget(self.meta_banner)

        self.sub_lbl = QLabel("选择年份月份查看对应工资建议 · 结构对标企微薪资明细表")
        self.sub_lbl.setStyleSheet("color: #374151;")
        root.addWidget(self.sub_lbl)

        # KPI strip
        kpi = QHBoxLayout()
        self.kpi_people = self._kpi_card("在册人数", "—")
        self.kpi_reported = self._kpi_card("已汇报", "—")
        self.kpi_unreported = self._kpi_card("未汇报", "—")
        self.kpi_payroll = self._kpi_card("建议发薪总额", "—")
        self.kpi_perf = self._kpi_card("绩效合计", "—")
        self.kpi_paydate = self._kpi_card("建议发薪日", "—")
        for w in (
            self.kpi_people,
            self.kpi_reported,
            self.kpi_unreported,
            self.kpi_payroll,
            self.kpi_perf,
            self.kpi_paydate,
        ):
            kpi.addWidget(w)
        root.addLayout(kpi)

        # actions
        bar = QHBoxLayout()
        self.refresh_btn = QPushButton("刷新仪表盘")
        self.refresh_btn.clicked.connect(self.reload)
        self.recalc_btn = QPushButton("按当前账期重新统筹")
        self.recalc_btn.clicked.connect(self.recalc_and_reload)
        self.export_btn = QPushButton("导出当前表")
        self.export_btn.clicked.connect(self.export_csv)
        self.mobile_btn = QPushButton("导出手机看板")
        self.mobile_btn.clicked.connect(self.export_mobile)
        self.open_xlsx_btn = QPushButton("打开完整Excel")
        self.open_xlsx_btn.clicked.connect(self.open_xlsx)
        bar.addWidget(self.refresh_btn)
        bar.addWidget(self.recalc_btn)
        bar.addWidget(self.export_btn)
        bar.addWidget(self.mobile_btn)
        bar.addWidget(self.open_xlsx_btn)
        bar.addStretch(1)
        root.addLayout(bar)

        self.table = QTableWidget(0, len(DASH_HEADERS))
        self.table.setHorizontalHeaderLabels(DASH_HEADERS)
        self.table.setAlternatingRowColors(True)
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        hdr = self.table.horizontalHeader()
        hdr.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        hdr.setStretchLastSection(True)
        self.table.setColumnWidth(1, 90)
        self.table.setColumnWidth(16, 140)  # 任职岗位
        self.table.setColumnWidth(20, 120)  # 发卡户名
        self.table.setColumnWidth(22, 320)  # 待遇建议
        root.addWidget(self.table, stretch=1)

        self._refresh_period_selectors(prefer=None)
        self.reload()

    def _kpi_card(self, title: str, value: str) -> QWidget:
        box = QWidget()
        box.setStyleSheet(
            "QWidget { background: #F8FAFC; border: 1px solid #E5E7EB; border-radius: 10px; }"
            "QLabel#kpiTitle { color: #374151; font-size: 12px; background: transparent; }"
            "QLabel#kpiValue { color: #111827; font-size: 20px; font-weight: 700; background: transparent; }"
        )
        lay = QVBoxLayout(box)
        lay.setContentsMargins(14, 10, 14, 10)
        t = QLabel(title)
        t.setObjectName("kpiTitle")
        v = QLabel(value)
        v.setObjectName("kpiValue")
        lay.addWidget(t)
        lay.addWidget(v)
        box._value_lbl = v  # type: ignore[attr-defined]
        return box

    def _set_kpi(self, card: QWidget, text: str) -> None:
        card._value_lbl.setText(text)  # type: ignore[attr-defined]

    def hub(self) -> Path:
        return Path(self.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")

    def current_period(self) -> str:
        if self.selected_period:
            return self.selected_period
        y = self.year_combo.currentData()
        m = self.month_combo.currentData()
        if y and m:
            return format_period(int(y), int(m))
        return date.today().strftime("%Y-%m")

    def _refresh_period_selectors(self, prefer: str | None = None) -> None:
        hub = self.hub()
        periods = list_available_periods(hub)
        if not periods:
            # 至少给当前年前后一年可选
            y0 = date.today().year
            periods = [format_period(y, m) for y in (y0, y0 - 1) for m in range(12, 0, -1)]

        prefer = prefer or self.selected_period
        if not prefer:
            # 优先「工资建议_*.xlsx」，再退到其它统筹表
            for per in periods:
                wage = hub / "人效产出" / per / f"工资建议_{per}.xlsx"
                if wage.exists():
                    prefer = per
                    break
            if not prefer:
                for per in periods:
                    if latest_company_xlsx(hub, per):
                        prefer = per
                        break
            prefer = prefer or periods[0]

        self._period_changing = True
        try:
            years = sorted({int(p.split("-")[0]) for p in periods}, reverse=True)
            # 保证 prefer 的年在列表里
            py = int(prefer.split("-")[0])
            if py not in years:
                years = sorted(set(years) | {py}, reverse=True)
            self.year_combo.clear()
            for y in years:
                self.year_combo.addItem(f"{y}年", y)

            self.period_combo.clear()
            for per in periods:
                meta = load_period_meta(hub, per, self.cfg)
                pay = meta.get("pay_date") or ""
                has = "有表" if latest_company_xlsx(hub, per) else "仅毛利/待生成"
                label = f"{period_label_zh(per)} · 发薪{pay} · {has}"
                self.period_combo.addItem(label, per)

            self._set_year_month_ui(prefer)
            # 快捷下拉选中
            idx = self.period_combo.findData(prefer)
            if idx >= 0:
                self.period_combo.setCurrentIndex(idx)
            self.selected_period = prefer
        finally:
            self._period_changing = False

    def _set_year_month_ui(self, period: str) -> None:
        y, m = period.split("-")
        yi = self.year_combo.findData(int(y))
        if yi >= 0:
            self.year_combo.setCurrentIndex(yi)
        else:
            self.year_combo.addItem(f"{y}年", int(y))
            self.year_combo.setCurrentIndex(self.year_combo.count() - 1)
        self.month_combo.setCurrentIndex(max(0, int(m) - 1))

    def _on_year_month_changed(self, _idx: int = 0) -> None:
        if self._period_changing:
            return
        y = self.year_combo.currentData()
        m = self.month_combo.currentData()
        if not y or not m:
            return
        period = format_period(int(y), int(m))
        self.selected_period = period
        # 同步快捷下拉（若有该项）
        self._period_changing = True
        try:
            si = self.period_combo.findData(period)
            if si >= 0:
                self.period_combo.setCurrentIndex(si)
        finally:
            self._period_changing = False
        self.reload(period=period)

    def _on_period_shortcut(self, _idx: int = 0) -> None:
        if self._period_changing:
            return
        period = self.period_combo.currentData()
        if not period:
            return
        self._period_changing = True
        try:
            self._set_year_month_ui(str(period))
            self.selected_period = str(period)
        finally:
            self._period_changing = False
        self.reload(period=str(period))

    def reload_from_selectors(self) -> None:
        self.reload(period=self.current_period())

    def _update_meta_banner(self, period: str) -> None:
        meta = load_period_meta(self.hub(), period, self.cfg)
        self.period_meta = meta
        wp = meta.get("wage_period") or period
        wl = meta.get("wage_period_label") or period_label_zh(wp)
        pay = meta.get("pay_date") or ""
        pay_l = meta.get("pay_date_label") or pay
        sales = meta.get("sales_period") or wp
        # 销售毛利月用「6月」这种老板口径
        try:
            sm = int(str(sales).split("-")[1])
            sales_zh = f"{sm}月"
        except Exception:  # noqa: BLE001
            sales_zh = str(sales)
        self.meta_banner.setText(
            f"工资所属月 {wp}（{wl}）　·　建议发薪日 {pay}（{pay_l}）　·　销售毛利月={sales_zh}（与工资所属月相同）"
        )
        self._set_kpi(self.kpi_paydate, str(pay or "—"))

    def reload(self, period: str | None = None) -> None:
        period = period or self.selected_period or self.current_period()
        self.selected_period = period
        self._update_meta_banner(period)

        path = latest_company_xlsx(self.hub(), period)
        if path is None:
            self.xlsx_path = None
            self.rows = []
            self.table.setRowCount(0)
            self._set_kpi(self.kpi_people, "0")
            self._set_kpi(self.kpi_reported, "0")
            self._set_kpi(self.kpi_unreported, "0")
            self._set_kpi(self.kpi_payroll, "—")
            self._set_kpi(self.kpi_perf, "—")
            meta = self.period_meta
            self.sub_lbl.setText(
                f"账期 {period_label_zh(period)} 还没有工资建议表。"
                f"发薪日将标成 {meta.get('pay_date')}。"
                f"喂完该月销售毛利后，点「按当前账期重新统筹」即可生成。"
            )
            return

        self.xlsx_path = path
        try:
            self.rows = load_dashboard_rows(path)
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "读取失败", str(e))
            return

        # 行内缺账期字段时，用元数据补齐展示
        meta = self.period_meta
        for r in self.rows:
            if not r.get("wage_period"):
                r["wage_period"] = meta.get("wage_period") or period
            if not r.get("pay_date"):
                r["pay_date"] = meta.get("pay_date") or ""

        self._render()
        self.sub_lbl.setText(
            f"数据来源：{path.name} · 共 {len(self.rows)} 人 · "
            f"工资所属月 {meta.get('wage_period')} · 建议发薪日 {meta.get('pay_date')} · "
            f"销售毛利月={meta.get('sales_period')}"
        )

    def _render(self) -> None:
        rows = self.rows
        reported = sum(1 for r in rows if str(r.get("reported")) in {"是", "True", "true", "1"})
        unreported = len(rows) - reported
        total_pay = sum(float(r.get("suggested_total") or 0) for r in rows)
        total_perf = sum(float(r.get("perf_bonus") or 0) for r in rows)
        self._set_kpi(self.kpi_people, str(len(rows)))
        self._set_kpi(self.kpi_reported, str(reported))
        self._set_kpi(self.kpi_unreported, str(unreported))
        self._set_kpi(self.kpi_payroll, f"¥{total_pay:,.0f}")
        self._set_kpi(self.kpi_perf, f"¥{total_perf:,.0f}")
        pay = (self.period_meta or {}).get("pay_date") or next(
            (r.get("pay_date") for r in rows if r.get("pay_date")), "—"
        )
        self._set_kpi(self.kpi_paydate, str(pay))

        self.table.setRowCount(len(rows))
        white = QColor("#FFFFFF")
        zebra = QColor("#F3F4F6")
        for i, r in enumerate(rows):
            vals = [
                r.get("rank") or i + 1,
                r.get("person_name") or "",
                r.get("dept") or "",
                r.get("wage_period") or "",
                r.get("pay_date") or "",
                r.get("reported") or "",
                f"{float(r.get('score') or 0):.1f}",
                r.get("grade") or "",
                f"{float(r.get('fixed_base') or 0):.0f}",
                f"{float(r.get('perf_bonus') or 0):.0f}",
                f"{float(r.get('attendance_bonus') or 0):.0f}",
                f"{float(r.get('post_allowance') or 0):.0f}",
                f"{float(r.get('special_bonus') or 0):.0f}",
                f"{float(r.get('suggested_total') or 0):.0f}",
                f"{float(r.get('sales_pay_cap') or 0):.0f}",
                f"{float(r.get('sales_gross_profit') or 0):.0f}",
                r.get("role_titles") or "",
                f"{float(r.get('hist_cost') or 0):.0f}",
                f"{float(r.get('hist_social') or 0):.0f}",
                f"{float(r.get('hist_payout') or 0):.0f}",
                r.get("card_names") or "",
                r.get("risk") or "",
                r.get("advice") or "",
            ]
            bg = white if i % 2 == 0 else zebra
            for j, v in enumerate(vals):
                from .ui_tips import tip_item

                item = tip_item(v)
                if j in {6, 8, 9, 10, 11, 12, 13, 14, 15, 17, 18, 19}:
                    item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                item.setBackground(QBrush(bg))
                item.setForeground(QBrush(QColor("#111827")))
                if j == 13:  # 建议合计加粗
                    f = item.font()
                    f.setBold(True)
                    item.setFont(f)
                self.table.setItem(i, j, item)

    def recalc_and_reload(self) -> None:
        try:
            from .company_orchestrate import run_company_orchestrate

            wage_period = self.current_period()
            y, m = wage_period.split("-")
            year, month = int(y), int(m)
            self.sub_lbl.setText(f"正在生成 {period_label_zh(wage_period)} 工资建议…")
            self.sub_lbl.repaint()
            summary = run_company_orchestrate(
                self.cfg, iterations=200, year=year, month=month, wage_period=wage_period
            )
            self._refresh_period_selectors(prefer=wage_period)
            self.reload(period=wage_period)
            QMessageBox.information(
                self,
                "工资建议已刷新",
                f"工资所属月：{summary.get('wage_period_label') or summary.get('wage_period')}\n"
                f"建议发薪日：{summary.get('pay_date_label') or summary.get('pay_date')}\n"
                f"销售毛利月 = {summary.get('sales_period') or wage_period}\n"
                f"人数 {summary.get('roster_people')} · 建议发薪总额 {summary.get('total_suggested_payroll')} 元\n"
                f"销售毛利已登记 {summary.get('sales_people')} 人",
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "统筹失败", str(e))

    def export_csv(self) -> None:
        if not self.rows:
            QMessageBox.information(self, "提示", "没有可导出的数据")
            return
        period = self.current_period()
        default = Path.home() / "Desktop" / f"泽众智管_薪资结构_{period}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "导出仪表盘", str(default), "CSV (*.csv)")
        if not path:
            return
        import csv

        with open(path, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            meta = self.period_meta or load_period_meta(self.hub(), period, self.cfg)
            w.writerow(
                [
                    f"工资所属月 {meta.get('wage_period')}",
                    f"建议发薪日 {meta.get('pay_date')}",
                    f"销售毛利月={meta.get('sales_period')}",
                ]
            )
            w.writerow(DASH_HEADERS)
            for i, r in enumerate(self.rows):
                w.writerow(
                    [
                        r.get("rank") or i + 1,
                        r.get("person_name"),
                        r.get("dept"),
                        r.get("wage_period"),
                        r.get("pay_date"),
                        r.get("reported"),
                        r.get("score"),
                        r.get("grade"),
                        r.get("fixed_base"),
                        r.get("perf_bonus"),
                        r.get("attendance_bonus"),
                        r.get("post_allowance"),
                        r.get("special_bonus"),
                        r.get("suggested_total"),
                        r.get("sales_pay_cap"),
                        r.get("sales_gross_profit"),
                        r.get("role_titles"),
                        r.get("hist_cost"),
                        r.get("hist_social"),
                        r.get("hist_payout"),
                        r.get("card_names"),
                        r.get("risk"),
                        r.get("advice"),
                    ]
                )
        QMessageBox.information(self, "已导出", path)

    def export_mobile(self) -> None:
        try:
            from .mobile_export import export_mobile_sync

            period = self.current_period()
            path = export_mobile_sync(self.cfg, period=period)
            QMessageBox.information(
                self,
                "手机看板已导出",
                f"账期 {period}\n已生成：\n{path}\n\nAirDrop 到 iPhone，用「泽众智管」打开即可更新。",
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "导出失败", str(e))

    def open_xlsx(self) -> None:
        import subprocess

        if not self.xlsx_path or not self.xlsx_path.exists():
            QMessageBox.information(self, "提示", "还没有 Excel 结果文件")
            return
        subprocess.Popen(["open", str(self.xlsx_path)])
