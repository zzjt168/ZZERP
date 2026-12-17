"""管家婆架构 ERP 壳 —— 深色侧栏 + 飞出业务图 + 顶栏页签 + 概况。

智能模块（销售作战/盖章/汇报等）挂在「短信」之后，经 on_open_smart 回调打开。
"""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import QEvent, QObject, QPoint, Qt, QTimer
from PyQt6.QtGui import QColor, QFont, QMouseEvent, QPainter
from PyQt6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QTabBar,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .access import session_from_cfg
from .erp_menu import FULL_MENU, company_name, find_item
from .erp_store import DOC_TYPES, ErpStore

# 管家婆风格色
NAV_BG = "#1F2937"
NAV_FG = "#F3F4F6"
NAV_ACTIVE = "#374151"
ACCENT = "#E11D48"
CARD_BG = "#FFFFFF"
PAGE_BG = "#F3F4F6"


class _Flyout(QFrame):
    """侧栏飞出：清晰标题 + 分栏入口（避免糊字/叠字）。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("erpFlyout")
        self.setStyleSheet(
            f"""
            QFrame#erpFlyout {{
                background: {CARD_BG};
                border: 1px solid #E5E7EB;
                border-top: 3px solid {ACCENT};
                border-radius: 4px;
            }}
            QLabel#flyTitle {{
                color: {ACCENT};
                font-size: 14px;
                font-weight: 700;
                padding: 4px 2px 8px 2px;
            }}
            QLabel#flyCol {{
                color: #6B7280;
                font-size: 12px;
                font-weight: 600;
                padding: 6px 0 4px 0;
            }}
            QPushButton#flyItem {{
                text-align: left;
                padding: 6px 8px;
                border: none;
                background: transparent;
                color: #111827;
                font-size: 13px;
            }}
            QPushButton#flyItem:hover {{
                background: #F3F4F6;
                color: {ACCENT};
            }}
            QLabel#flyNew {{
                color: {ACCENT};
                font-size: 12px;
                padding-left: 4px;
            }}
            """
        )
        self.hide()
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(14, 12, 14, 12)
        self._lay.setSpacing(4)
        self._on_pick: Callable[[dict[str, Any]], None] | None = None
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def set_picker(self, fn: Callable[[dict[str, Any]], None]) -> None:
        self._on_pick = fn

    def schedule_hide(self) -> None:
        self._hide_timer.start(450)

    def cancel_hide(self) -> None:
        self._hide_timer.stop()

    def enterEvent(self, event) -> None:  # noqa: N802
        self.cancel_hide()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        self.schedule_hide()
        super().leaveEvent(event)

    def show_nav(self, nav: dict[str, Any], global_pos: QPoint) -> None:
        cols = list(nav.get("columns") or [])
        # 智管模块无分栏时，合成一列「进入」——与手机端飞出展开一致
        if not cols and nav.get("kind") == "smart" and nav.get("module"):
            cols = [
                {
                    "title": "智管模块",
                    "items": [
                        {
                            "id": f"open_{nav.get('id')}",
                            "title": f"进入{nav.get('title') or '模块'}",
                            "status": "live",
                            "module": nav.get("module"),
                            "blurb": nav.get("blurb") or "",
                        }
                    ],
                }
            ]
        if not cols:
            self.hide()
            return
        while self._lay.count():
            item = self._lay.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        title = QLabel(str(nav.get("flyout_title") or nav.get("title") or ""))
        title.setObjectName("flyTitle")
        title.setWordWrap(False)
        self._lay.addWidget(title)
        blurb = str(nav.get("blurb") or "").strip()
        if blurb and nav.get("kind") == "smart":
            tip = QLabel(blurb)
            tip.setWordWrap(True)
            tip.setStyleSheet("color:#6B7280; font-size:12px; padding:0 2px 8px 2px;")
            self._lay.addWidget(tip)

        row = QHBoxLayout()
        row.setSpacing(18)
        for col in cols:
            col_w = QVBoxLayout()
            col_w.setSpacing(2)
            head = QLabel(str(col.get("title") or ""))
            head.setObjectName("flyCol")
            col_w.addWidget(head)
            for it in col.get("items") or []:
                line = QHBoxLayout()
                btn = QPushButton(str(it.get("title") or ""))
                btn.setObjectName("flyItem")
                btn.setCursor(Qt.CursorShape.PointingHandCursor)
                btn.clicked.connect(lambda _=False, item=it: self._pick(item))
                line.addWidget(btn, stretch=1)
                if it.get("can_new"):
                    plus = QLabel("+ 新增")
                    plus.setObjectName("flyNew")
                    line.addWidget(plus)
                if it.get("status") == "soon":
                    soon = QLabel("即将")
                    soon.setStyleSheet("color:#9CA3AF; font-size:11px;")
                    line.addWidget(soon)
                col_w.addLayout(line)
            col_w.addStretch(1)
            wrap = QWidget()
            wrap.setLayout(col_w)
            wrap.setMinimumWidth(160)
            row.addWidget(wrap)
        box = QWidget()
        box.setLayout(row)
        self._lay.addWidget(box)
        self.adjustSize()
        # 贴在侧栏右侧，避免被裁切（侧栏宽与 ErpPage.DRAWER_W 一致）
        parent = self.parentWidget()
        if parent is not None:
            local = parent.mapFromGlobal(global_pos)
            x = max(getattr(parent, "DRAWER_W", 168), local.x())
            y = max(8, min(local.y() - 20, parent.height() - self.sizeHint().height() - 8))
            self.move(x, y)
        self.resize(self.sizeHint())
        self.show()
        self.raise_()

    def _pick(self, item: dict[str, Any]) -> None:
        self.hide()
        if self._on_pick:
            self._on_pick(item)


class _NavBtn(QFrame):
    def __init__(self, nav: dict[str, Any], on_click, on_hover, parent=None) -> None:
        super().__init__(parent)
        self.nav = nav
        self._on_click = on_click
        self._on_hover = on_hover
        self.setObjectName("erpNavBtn")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(44)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(12, 0, 8, 0)
        icon = QLabel(str(nav.get("icon") or "·"))
        icon.setStyleSheet("color:#F9FAFB; font-size:15px; background:transparent;")
        title = QLabel(str(nav.get("title") or ""))
        title.setStyleSheet("color:#F3F4F6; font-size:13px; background:transparent;")
        lay.addWidget(icon)
        lay.addWidget(title, stretch=1)
        self._active = False
        self._refresh()

    def set_active(self, active: bool) -> None:
        self._active = active
        self._refresh()

    def _refresh(self) -> None:
        if self.nav.get("id") == "smart_divider":
            self.setStyleSheet(
                "QFrame#erpNavBtn { background:transparent; border:none; border-top:1px solid #4B5563; margin-top:6px; }"
            )
            return
        bg = NAV_ACTIVE if self._active else "transparent"
        bar = f"border-left:3px solid {ACCENT};" if self._active else "border-left:3px solid transparent;"
        self.setStyleSheet(
            f"QFrame#erpNavBtn {{ background:{bg}; {bar} }}"
            f"QFrame#erpNavBtn:hover {{ background:{NAV_ACTIVE}; }}"
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.nav.get("id") != "smart_divider":
            self._on_click(self.nav, self)
        super().mousePressEvent(event)

    def enterEvent(self, event) -> None:  # noqa: N802
        if self.nav.get("columns") or self.nav.get("kind") == "smart":
            self._on_hover(self.nav, self)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: N802
        super().leaveEvent(event)


class _OverviewPage(QWidget):
    def __init__(self, store: ErpStore, on_open_item, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.on_open_item = on_open_item
        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)
        root.setSpacing(12)

        head = QLabel("经营情况")
        head.setFont(QFont("PingFang SC", 15, QFont.Weight.Bold))
        head.setStyleSheet("color:#111827;")
        root.addWidget(head)

        self.kpi_row = QHBoxLayout()
        self.kpi_cards: list[QLabel] = []
        for _ in range(3):
            card = QLabel("—")
            card.setWordWrap(True)
            card.setMinimumHeight(88)
            card.setStyleSheet(
                "background:#EFF6FF; border:1px solid #BFDBFE; border-radius:8px; padding:12px; color:#1E3A8A;"
            )
            self.kpi_cards.append(card)
            self.kpi_row.addWidget(card)
        root.addLayout(self.kpi_row)

        flow = QLabel("常用开单")
        flow.setFont(QFont("PingFang SC", 14, QFont.Weight.Bold))
        flow.setStyleSheet("color:#111827; margin-top:8px;")
        root.addWidget(flow)

        btns = QHBoxLayout()
        for iid, title in [
            ("so", "销售订单"),
            ("outbound", "销售单"),
            ("po", "进货订单"),
            ("inbound", "进货单"),
            ("receipt", "收款单"),
            ("payment", "付款单"),
        ]:
            b = QPushButton(title)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setStyleSheet(
                f"QPushButton {{ border:1px solid #F59E0B; border-radius:16px; padding:8px 14px; color:#111827; background:#FFF; }}"
                f"QPushButton:hover {{ background:#FFFBEB; color:{ACCENT}; }}"
            )
            b.clicked.connect(lambda _=False, i=iid, t=title: self.on_open_item({"id": i, "title": t, "status": "live", "doc_type": i}))
            btns.addWidget(b)
        btns.addStretch(1)
        root.addLayout(btns)

        recent_head = QLabel("最近单据")
        recent_head.setFont(QFont("PingFang SC", 14, QFont.Weight.Bold))
        recent_head.setStyleSheet("color:#111827; margin-top:8px;")
        root.addWidget(recent_head)

        self.recent_table = QTableWidget(0, 4)
        self.recent_table.setHorizontalHeaderLabels(["单号", "类型", "往来", "金额"])
        self.recent_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.recent_table.setMaximumHeight(220)
        self.recent_table.setAlternatingRowColors(True)
        self.recent_table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.recent_table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.recent_table.cellClicked.connect(self._on_recent_click)
        root.addWidget(self.recent_table)
        self._recent_rows: list[dict[str, Any]] = []

        self.hint = QLabel("")
        self.hint.setWordWrap(True)
        self.hint.setStyleSheet("color:#374151; background:#F8FAFC; border:1px solid #E5E7EB; padding:10px; border-radius:6px;")
        root.addWidget(self.hint)
        root.addStretch(1)
        self.reload()

    def _on_recent_click(self, row: int, _col: int) -> None:
        if row < 0 or row >= len(self._recent_rows):
            return
        r = self._recent_rows[row]
        dt = str(r.get("doc_type") or "")
        if dt not in DOC_TYPES:
            return
        title = DOC_TYPES[dt].split("（")[0]
        self.on_open_item({"id": dt, "title": title, "status": "live", "doc_type": dt})

    def reload(self) -> None:
        d = self.store.dashboard()
        cards = [
            ("今日利润(元)", "—", "接通销售单后自动汇总"),
            ("草稿单据", str(d.get("draft") or 0), "待确认"),
            ("库存 SKU", f"{d.get('stock_skus') or 0}", f"数量合计 {float(d.get('stock_qty') or 0):,.0f}"),
        ]
        for lab, (title, val, sub) in zip(self.kpi_cards, cards):
            lab.setText(f"<div style='font-size:12px;color:#1E40AF'>{title}</div>"
                        f"<div style='font-size:22px;font-weight:700;margin-top:4px'>{val}</div>"
                        f"<div style='font-size:12px;color:#64748B;margin-top:4px'>{sub}</div>")
        parts = [f"{DOC_TYPES[k].split('（')[0]} {v}" for k, v in (d.get("counts") or {}).items()]
        self.hint.setText(
            "分工：管家婆继续开单（正本）；本页是备份壳，可应急开单。"
            "日常请把管家婆导出放进「部门台账/管家婆导出」再点顶栏「吸收管家婆」。\n"
            "单据统计：" + " · ".join(parts) + " · 单号例 XSDD2607230012。"
        )
        recent = self.store.list_documents(limit=12)
        self._recent_rows = recent
        self.recent_table.setRowCount(len(recent))
        for i, r in enumerate(recent):
            dt = str(r.get("doc_type") or "")
            type_label = DOC_TYPES.get(dt, dt).split("（")[0]
            vals = [
                r.get("doc_no") or "",
                type_label,
                r.get("partner_name") or "",
                f"{float(r.get('total_amt') or 0):,.2f}",
            ]
            for c, t in enumerate(vals):
                self.recent_table.setItem(i, c, QTableWidgetItem(str(t)))


class _DocListPage(QWidget):
    def __init__(self, store: ErpStore, doc_type: str, title: str, user_fn, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.doc_type = doc_type
        self.user_fn = user_fn
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 12)
        bar = QHBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setFont(QFont("PingFang SC", 14, QFont.Weight.Bold))
        bar.addWidget(self.title_lbl)
        bar.addStretch(1)
        add = QPushButton("+ 新增")
        add.setStyleSheet(f"background:{ACCENT}; color:white; border:none; padding:6px 14px; border-radius:4px;")
        add.clicked.connect(self.quick_create)
        ref = QPushButton("刷新")
        ref.clicked.connect(self.reload)
        bar.addWidget(add)
        bar.addWidget(ref)
        root.addLayout(bar)
        self.table = QTableWidget(0, 7)
        self.table.setHorizontalHeaderLabels(["单号", "日期", "往来", "数量", "金额", "状态", "备注"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, stretch=1)
        self.footer = QLabel("合计 —")
        self.footer.setStyleSheet(f"background:#FFF1F2; color:#9F1239; padding:8px; border:1px solid #FECDD3;")
        root.addWidget(self.footer)
        self.reload()

    def reload(self) -> None:
        rows = self.store.list_documents(self.doc_type)
        self.table.setRowCount(len(rows))
        total = 0.0
        zh = {"draft": "草稿", "confirmed": "已完成", "void": "已作废"}
        for i, r in enumerate(rows):
            total += float(r.get("total_amt") or 0)
            vals = [
                r.get("doc_no") or "",
                r.get("doc_date") or "",
                r.get("partner_name") or "",
                f"{float(r.get('total_qty') or 0):.2f}",
                f"{float(r.get('total_amt') or 0):,.2f}",
                zh.get(r.get("status"), r.get("status")),
                (r.get("remark") or "")[:40],
            ]
            for c, t in enumerate(vals):
                self.table.setItem(i, c, QTableWidgetItem(str(t)))
        self.footer.setText(f"合计 {len(rows)} 单 · 金额 {total:,.2f} 元")

    def quick_create(self) -> None:
        try:
            if self.doc_type in {"receipt", "payment", "other_expense"}:
                doc = self.store.create_document(
                    self.doc_type,
                    partner_name="未命名往来",
                    remark="快捷新增",
                    created_by=self.user_fn(),
                    total_amt_override=0.01,
                )
            else:
                doc = self.store.create_document(
                    self.doc_type,
                    partner_name="未命名往来",
                    warehouse="默认仓",
                    remark="快捷新增",
                    created_by=self.user_fn(),
                    lines=[{"sku": "TMP", "product_name": "待改品名", "qty": 1, "price": 0}],
                )
            QMessageBox.information(self, "已新增草稿", f"单号 {doc['doc_no']}\n请在列表中继续完善。")
            self.reload()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "新增失败", str(e))


class _SoonPage(QWidget):
    def __init__(self, title: str, parent=None) -> None:
        super().__init__(parent)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 24, 24, 24)
        t = QLabel(title)
        t.setFont(QFont("PingFang SC", 16, QFont.Weight.Bold))
        t.setStyleSheet("color:#111827;")
        tip = QLabel("菜单骨架已挂好（对齐管家婆）。本入口内容后续充实，不影响先开单、先看概况。")
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#374151; font-size:13px;")
        lay.addWidget(t)
        lay.addWidget(tip)
        lay.addStretch(1)


class _ReportPage(QWidget):
    """对账 / 分析 / 订单执行 — 电脑端真数据页。"""

    def __init__(self, store: ErpStore, mode: str, title: str, parent=None) -> None:
        super().__init__(parent)
        self.store = store
        self.mode = mode
        self.title = title
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 12)
        bar = QHBoxLayout()
        lbl = QLabel(title)
        lbl.setFont(QFont("PingFang SC", 14, QFont.Weight.Bold))
        bar.addWidget(lbl)
        bar.addStretch(1)
        ref = QPushButton("刷新")
        ref.clicked.connect(self.reload)
        bar.addWidget(ref)
        root.addLayout(bar)
        self.kpi = QLabel("")
        self.kpi.setStyleSheet("background:#FFF1F2;color:#9F1239;padding:8px;border:1px solid #FECDD3;")
        root.addWidget(self.kpi)
        self.table = QTableWidget(0, 7)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, stretch=1)
        self.reload()

    def reload(self) -> None:
        mode = self.mode
        if mode in {"customer_recon", "supplier_recon"}:
            kind = "supplier" if mode == "supplier_recon" else "customer"
            rows = self.store.partner_balances(kind)
            self.table.setColumnCount(6)
            self.table.setHorizontalHeaderLabels(["往来", "联系人", "电话", "借方", "贷方", "余额"])
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for c, t in enumerate(
                    [
                        r.get("name"),
                        r.get("contact"),
                        r.get("phone"),
                        f"{float(r.get('debit') or 0):,.2f}",
                        f"{float(r.get('credit') or 0):,.2f}",
                        f"{float(r.get('balance') or 0):,.2f}",
                    ]
                ):
                    self.table.setItem(i, c, QTableWidgetItem(str(t or "")))
            self.kpi.setText(f"{self.title} · {len(rows)} 户有余额")
            return
        if mode in {"so_exec", "po_exec"}:
            otype = "po" if mode == "po_exec" else "so"
            rows = self.store.order_exec(otype)
            self.table.setColumnCount(7)
            self.table.setHorizontalHeaderLabels(["订单号", "日期", "往来", "订量", "已执行", "执行%", "状态"])
            self.table.setRowCount(len(rows))
            for i, r in enumerate(rows):
                for c, t in enumerate(
                    [
                        r.get("doc_no"),
                        r.get("doc_date"),
                        r.get("partner_name"),
                        f"{float(r.get('order_qty') or 0):.2f}",
                        f"{float(r.get('fulfilled_qty') or 0):.2f}",
                        f"{r.get('exec_pct')}%",
                        r.get("status"),
                    ]
                ):
                    self.table.setItem(i, c, QTableWidgetItem(str(t or "")))
            self.kpi.setText(f"{self.title} · {len(rows)} 单")
            return
        kind = "purchase" if mode == "purchase_analysis" else "sales"
        data = self.store.analysis_summary(kind, period="month")
        k = data.get("kpis") or {}
        if kind == "purchase":
            self.kpi.setText(
                f"进货 {float(k.get('inbound_amt') or 0):,.2f} · 付款 {float(k.get('payment_amt') or 0):,.2f}"
            )
        else:
            self.kpi.setText(
                f"收入 {float(k.get('sales_amt') or 0):,.2f} · 成本 {float(k.get('sales_cost') or 0):,.2f} · "
                f"利润 {float(k.get('profit') or 0):,.2f}"
            )
        hot = data.get("hot_products") or []
        trend = data.get("trend") or []
        if hot:
            self.table.setColumnCount(3)
            self.table.setHorizontalHeaderLabels(["热销品", "数量", "金额"])
            self.table.setRowCount(len(hot))
            for i, r in enumerate(hot):
                for c, t in enumerate(
                    [r.get("name") or r.get("sku"), f"{float(r.get('qty') or 0):.2f}", f"{float(r.get('amt') or 0):,.2f}"]
                ):
                    self.table.setItem(i, c, QTableWidgetItem(str(t or "")))
        else:
            self.table.setColumnCount(2)
            self.table.setHorizontalHeaderLabels(["月份", "销售额"])
            self.table.setRowCount(len(trend))
            for i, r in enumerate(trend):
                self.table.setItem(i, 0, QTableWidgetItem(str(r.get("ym") or r.get("month") or r.get("label") or "")))
                amt = r.get("amt") if r.get("amt") is not None else r.get("sales_amt")
                self.table.setItem(i, 1, QTableWidgetItem(f"{float(amt or 0):,.2f}"))


class _InventoryPage(QWidget):
    def __init__(self, store: ErpStore, parent=None, *, title: str = "库存查询") -> None:
        super().__init__(parent)
        self.store = store
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 12)
        tip = "商品列表（与手机同数据；同编号多仓已合并）" if "商品" in title else "库存查询（进货单确认入库 / 销售单确认出库自动加减）"
        root.addWidget(QLabel(tip))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["货号", "品名", "单位", "库存", "成本", "售价"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table)
        self.reload()

    def reload(self) -> None:
        rows = self.store.inventory_rows()
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            vals = [
                r.get("sku") or "",
                r.get("name") or "",
                r.get("unit") or "",
                f"{float(r.get('stock_qty') or 0):.2f}",
                f"{float(r.get('cost') or 0):.4f}",
                f"{float(r.get('price') or 0):.4f}",
            ]
            for c, t in enumerate(vals):
                self.table.setItem(i, c, QTableWidgetItem(str(t)))


class _EdgeHandle(QFrame):
    """侧栏收起后，左缘中间小条（类似 iPhone 侧滑把手），点击展开。"""

    def __init__(self, on_click, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._on_click = on_click
        self.setObjectName("erpEdgeHandle")
        self.setFixedWidth(14)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("展开菜单")
        self.setStyleSheet("QFrame#erpEdgeHandle { background: transparent; border: none; }")

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._on_click()
        super().mousePressEvent(event)

    def paintEvent(self, event) -> None:  # noqa: N802
        super().paintEvent(event)
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        # 中间竖条，像苹果侧边把手
        bar_w, bar_h = 4, 44
        x = (self.width() - bar_w) // 2
        y = (self.height() - bar_h) // 2
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#9CA3AF"))
        p.drawRoundedRect(x, y, bar_w, bar_h, 2, 2)
        p.end()


class ErpPage(QWidget):
    """管家婆主壳：Mac 大屏左侧栏固定展开（与网页一致；手机窄屏才自动藏）。"""

    DRAWER_W = 168
    # Mac / 桌面：侧栏固定，不因点内容区而隐藏
    SIDEBAR_FIXED = True

    def __init__(
        self,
        cfg: dict[str, Any],
        parent: QWidget | None = None,
        *,
        on_open_smart: Callable[[str], None] | None = None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.store = ErpStore(cfg)
        self.on_open_smart = on_open_smart
        self._nav_btns: list[_NavBtn] = []
        self._pages: dict[str, QWidget] = {}
        self._tab_keys: list[str] = []
        self._drawer_open = True

        self.setStyleSheet(f"ErpPage {{ background:{PAGE_BG}; }}")
        shell = QHBoxLayout(self)
        shell.setContentsMargins(0, 0, 0, 0)
        shell.setSpacing(0)

        # —— 左侧导航（默认显示，占位对接截图）——
        self.drawer_panel = QFrame()
        self.drawer_panel.setObjectName("erpSide")
        self.drawer_panel.setFixedWidth(self.DRAWER_W)
        self.drawer_panel.setStyleSheet(f"QFrame#erpSide {{ background:{NAV_BG}; }}")
        side_lay = QVBoxLayout(self.drawer_panel)
        side_lay.setContentsMargins(0, 0, 0, 8)
        side_lay.setSpacing(0)
        brand = QLabel("ZZERP · 进销存")
        brand.setAlignment(Qt.AlignmentFlag.AlignCenter)
        brand.setStyleSheet(
            f"color:#FFF; font-weight:700; font-size:13px; padding:14px 8px; background:{ACCENT};"
        )
        side_lay.addWidget(brand)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setStyleSheet("QScrollArea { background:transparent; border:none; }")
        nav_host = QWidget()
        nav_host.setStyleSheet(f"background:{NAV_BG};")
        nav_lay = QVBoxLayout(nav_host)
        nav_lay.setContentsMargins(0, 4, 0, 4)
        nav_lay.setSpacing(0)
        for nav in FULL_MENU:
            btn = _NavBtn(nav, self._on_nav_click, self._on_nav_hover)
            self._nav_btns.append(btn)
            nav_lay.addWidget(btn)
        nav_lay.addStretch(1)
        scroll.setWidget(nav_host)
        side_lay.addWidget(scroll, stretch=1)
        shell.addWidget(self.drawer_panel)

        # —— 左缘小条（仅非固定模式使用；Mac 固定侧栏时隐藏）——
        self.edge_handle = _EdgeHandle(self.open_drawer, self)
        self.edge_handle.hide()
        if not self.SIDEBAR_FIXED:
            shell.addWidget(self.edge_handle)

        # —— 右侧内容（点这里会自动藏侧栏）——
        self.content_host = QWidget()
        self.content_host.setObjectName("erpContent")
        right = QVBoxLayout(self.content_host)
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)

        top = QFrame()
        top.setStyleSheet("background:#FFF; border-bottom:1px solid #E5E7EB;")
        top_lay = QHBoxLayout(top)
        top_lay.setContentsMargins(10, 8, 14, 4)
        self.menu_btn = QPushButton("☰")
        self.menu_btn.setFixedSize(36, 32)
        self.menu_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.menu_btn.setToolTip("左侧菜单（Mac 固定显示）")
        self.menu_btn.setStyleSheet(
            f"QPushButton {{ border:1px solid #E5E7EB; border-radius:6px; background:#FFF; font-size:16px; }}"
            f"QPushButton:hover {{ background:#F3F4F6; color:{ACCENT}; }}"
        )
        self.menu_btn.clicked.connect(self.toggle_drawer)
        if self.SIDEBAR_FIXED:
            self.menu_btn.hide()
        else:
            top_lay.addWidget(self.menu_btn)
        self.company_lbl = QLabel(f"公司名称：{company_name(cfg)}")
        self.company_lbl.setStyleSheet("color:#111827; font-size:13px; padding-left:8px;")
        top_lay.addWidget(self.company_lbl)
        top_lay.addStretch(1)
        absorb_btn = QPushButton("吸收管家婆")
        absorb_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        absorb_btn.setStyleSheet(
            f"QPushButton {{ border:1px solid {ACCENT}; color:{ACCENT}; padding:4px 12px; border-radius:4px; background:#FFF; }}"
            f"QPushButton:hover {{ background:#FFF1F2; }}"
        )
        absorb_btn.clicked.connect(self._absorb_gjp)
        top_lay.addWidget(absorb_btn)
        right.addWidget(top)

        self.tabs = QTabBar()
        self.tabs.setTabsClosable(True)
        self.tabs.setExpanding(False)
        self.tabs.setStyleSheet(
            f"""
            QTabBar::tab {{ background:#F3F4F6; color:#374151; padding:8px 14px; margin-right:2px; border:1px solid #E5E7EB; }}
            QTabBar::tab:selected {{ background:#FFF; color:{ACCENT}; border-top:2px solid {ACCENT}; }}
            """
        )
        self.tabs.currentChanged.connect(self._on_tab_changed)
        self.tabs.tabCloseRequested.connect(self._close_tab)
        right.addWidget(self.tabs)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, stretch=1)
        shell.addWidget(self.content_host, stretch=1)

        self.flyout = _Flyout(self)
        self.flyout.set_picker(self._open_menu_item)

        # 点非侧栏区域 → 自动隐藏（左缘小条 / ☰ 再展开）
        self._watch_content_clicks(self.content_host)

        self.open_overview()
        self.open_drawer()

    def _watch_content_clicks(self, root: QWidget) -> None:
        root.installEventFilter(self)
        for w in root.findChildren(QWidget):
            w.installEventFilter(self)

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        # Mac 大屏侧栏固定：点内容区不收起
        if self.SIDEBAR_FIXED:
            return super().eventFilter(obj, event)
        if self._drawer_open and event.type() in {
            QEvent.Type.MouseButtonPress,
            QEvent.Type.TabletPress,
            QEvent.Type.TouchBegin,
        }:
            if obj is self.menu_btn or (isinstance(obj, QWidget) and self.menu_btn.isAncestorOf(obj)):
                return super().eventFilter(obj, event)
            if isinstance(obj, QWidget) and (
                self.drawer_panel.isAncestorOf(obj) or obj is self.drawer_panel
            ):
                return super().eventFilter(obj, event)
            if isinstance(obj, QWidget) and (self.flyout.isAncestorOf(obj) or obj is self.flyout):
                return super().eventFilter(obj, event)
            if isinstance(obj, QWidget) and (
                obj is self.content_host or self.content_host.isAncestorOf(obj)
            ):
                self.close_drawer()
        return super().eventFilter(obj, event)

    def toggle_drawer(self) -> None:
        if self.SIDEBAR_FIXED:
            self.open_drawer()
            return
        if self._drawer_open:
            self.close_drawer()
        else:
            self.open_drawer()

    def open_drawer(self) -> None:
        self._drawer_open = True
        self.drawer_panel.show()
        self.edge_handle.hide()
        if not self.SIDEBAR_FIXED:
            self.menu_btn.setToolTip("收起左侧菜单")

    def close_drawer(self) -> None:
        if self.SIDEBAR_FIXED:
            return
        self._drawer_open = False
        self.flyout.hide()
        self.drawer_panel.hide()
        self.edge_handle.show()
        self.menu_btn.setToolTip("展开左侧菜单")

    def _current_user(self) -> str:
        return str((session_from_cfg(self.cfg).get("user") or "")).strip()

    def _absorb_gjp(self) -> None:
        try:
            from .gjp_one_click import one_click_absorb
            from .graspishop_bridge import api_status

            result = one_click_absorb(self.cfg)
            QMessageBox.information(
                self,
                "已吸收管家婆",
                f"{api_status(self.cfg)}\n\n{result.get('summary') or '完成'}",
            )
            self.reload()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "吸收失败", str(e))

    def _set_active_nav(self, nav_id: str) -> None:
        for b in self._nav_btns:
            b.set_active(b.nav.get("id") == nav_id)

    def _on_nav_hover(self, nav: dict[str, Any], btn: _NavBtn) -> None:
        if not self._drawer_open:
            return
        if not (nav.get("columns") or (nav.get("kind") == "smart" and nav.get("module"))):
            return
        self.flyout.cancel_hide()
        pos = btn.mapToGlobal(QPoint(btn.width(), 0))
        self.flyout.show_nav(nav, pos)
        self.flyout.raise_()

    def _on_nav_click(self, nav: dict[str, Any], btn: _NavBtn | None = None) -> None:
        """点一级菜单：商品/库存直达；有分栏则飞出；进内容页后侧栏可继续由内容区点击收起。"""
        nid = str(nav.get("id") or "")
        self._set_active_nav(nid)
        if nid == "overview" or nid == "favorites":
            self.open_overview()
            return
        if nid == "goods":
            self._open_page("goods", "商品列表", lambda: _InventoryPage(self.store, title="商品列表"))
            return
        if nid == "inventory":
            self._open_page("inventory", "库存查询", lambda: _InventoryPage(self.store, title="库存查询"))
            return
        if nav.get("columns") or (nav.get("kind") == "smart" and nav.get("module")):
            if not self._drawer_open:
                self.open_drawer()
            target = btn
            if target is None:
                for b in self._nav_btns:
                    if b.nav.get("id") == nid:
                        target = b
                        break
            if target is not None:
                self.flyout.cancel_hide()
                pos = target.mapToGlobal(QPoint(target.width(), 0))
                self.flyout.show_nav(nav, pos)
                self.flyout.raise_()
            return
        self._open_page(nid, str(nav.get("title")), lambda: _SoonPage(str(nav.get("title"))))

    def _open_menu_item(self, item: dict[str, Any]) -> None:
        iid = str(item.get("id") or "")
        title = str(item.get("title") or iid)
        status = item.get("status") or "soon"
        doc_type = item.get("doc_type")
        mod = item.get("module")
        if mod:
            self.flyout.hide()
            if self.on_open_smart:
                self.on_open_smart(str(mod))
            else:
                QMessageBox.information(self, title, str(item.get("blurb") or ""))
            return
        if iid == "goods_list" or title == "商品列表":
            self.flyout.hide()
            self._open_page("goods", "商品列表", lambda: _InventoryPage(self.store, title="商品列表"))
            return
        if iid in {"stock_query", "r_stock"} or title == "库存查询":
            self.flyout.hide()
            self._open_page("inventory", "库存查询", lambda: _InventoryPage(self.store, title="库存查询"))
            return
        if iid in {
            "customer_recon",
            "supplier_recon",
            "sales_analysis",
            "purchase_analysis",
            "so_exec",
            "po_exec",
        }:
            self.flyout.hide()
            self._open_page(
                f"report:{iid}",
                title,
                lambda m=iid, t=title: _ReportPage(self.store, m, t),
            )
            return
        if status == "live" and doc_type and doc_type in DOC_TYPES:
            self.flyout.hide()
            self._open_page(
                f"doc:{doc_type}",
                title,
                lambda dt=doc_type, t=title: _DocListPage(self.store, dt, t, self._current_user),
            )
            return
        if status == "live" and iid in DOC_TYPES:
            self.flyout.hide()
            self._open_page(
                f"doc:{iid}",
                title,
                lambda dt=iid, t=title: _DocListPage(self.store, dt, t, self._current_user),
            )
            return
        self.flyout.hide()
        self._open_page(f"soon:{iid}", title, lambda t=title: _SoonPage(t))

    def open_overview(self) -> None:
        self._set_active_nav("overview")
        self._open_page("overview", "概况", lambda: _OverviewPage(self.store, self._open_menu_item))

    def _open_page(self, key: str, title: str, factory) -> None:
        if key not in self._pages:
            page = factory()
            self._pages[key] = page
            self.stack.addWidget(page)
            self.tabs.addTab(title)
            self._tab_keys.append(key)
            self._watch_content_clicks(page)
        idx = self._tab_keys.index(key)
        self.tabs.setCurrentIndex(idx)
        self.stack.setCurrentWidget(self._pages[key])
        page = self._pages[key]
        if hasattr(page, "reload"):
            try:
                page.reload()
            except Exception:  # noqa: BLE001
                pass

    def _on_tab_changed(self, idx: int) -> None:
        if 0 <= idx < len(self._tab_keys):
            key = self._tab_keys[idx]
            self.stack.setCurrentWidget(self._pages[key])

    def _close_tab(self, idx: int) -> None:
        if idx < 0 or idx >= len(self._tab_keys):
            return
        if self._tab_keys[idx] == "overview" and len(self._tab_keys) == 1:
            return
        key = self._tab_keys.pop(idx)
        w = self._pages.pop(key)
        self.tabs.removeTab(idx)
        self.stack.removeWidget(w)
        w.deleteLater()
        if not self._tab_keys:
            self.open_overview()

    def reload(self) -> None:
        for p in self._pages.values():
            if hasattr(p, "reload"):
                try:
                    p.reload()
                except Exception:  # noqa: BLE001
                    pass

    def resizeEvent(self, event) -> None:  # noqa: N802
        super().resizeEvent(event)
        if self.flyout.isVisible():
            self.flyout.raise_()
