"""泽众智管 · 集团司令台与各部门指挥页。"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QFont
from PyQt6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .decision_engine import build_command_brief, persist_brief
from .modules_map import MODULES, module_by_id
from .product_lines import PRODUCT_LINES, ali_intl_summary, build_sales_line_brief, owner_to_line
from .roles import APPOINTMENTS, ROLE_RATES, role_allowance_detail
from .sales_contrib import load_period_json, sales_dir
from .zzjt_sales_sync import (
    credentials_hint,
    load_cached_snapshot,
    load_credentials,
    sync_zzjt_sales,
    zzjt_cfg,
)


SEVERITY_COLOR = {
    "red": QColor("#FEE2E2"),
    "yellow": QColor("#FEF3C7"),
    "green": QColor("#DCFCE7"),
}
SEVERITY_ZH = {"red": "红·必决", "yellow": "黄·关注", "green": "绿·正常"}


class CommandCenterPage(QWidget):
    """总经理总指挥首页。"""

    def __init__(
        self,
        cfg: dict[str, Any],
        on_open_module: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.on_open_module = on_open_module
        self.brief: dict[str, Any] = {}

        root = QVBoxLayout(self)

        title = QLabel("泽众集团 · 司令台")
        title.setFont(QFont("PingFang SC", 20, QFont.Weight.Bold))
        root.addWidget(title)

        self.sub = QLabel("站在总指挥高度：看见难点 → AI 给建议 → 各部门执行")
        self.sub.setStyleSheet("color: #374151;")
        root.addWidget(self.sub)

        kpi = QHBoxLayout()
        self.k_period = self._kpi("账期", "—")
        self.k_pay = self._kpi("建议发薪日", "—")
        self.k_gp = self._kpi("销售毛利", "—")
        self.k_wage = self._kpi("建议发薪", "—")
        self.k_cost = self._kpi("用工成本", "—")
        self.k_lights = self._kpi("红 / 黄 / 绿", "—")
        for w in (self.k_period, self.k_pay, self.k_gp, self.k_wage, self.k_cost, self.k_lights):
            kpi.addWidget(w)
        root.addLayout(kpi)

        bar = QHBoxLayout()
        refresh = QPushButton("刷新决策简报")
        refresh.clicked.connect(self.reload)
        save = QPushButton("保存简报到资料库")
        save.clicked.connect(self.save_brief)
        bar.addWidget(refresh)
        bar.addWidget(save)
        bar.addStretch(1)
        root.addLayout(bar)

        root.addWidget(QLabel("今日必决 / 重点事项"))
        self.must = QTableWidget(0, 5)
        self.must.setHorizontalHeaderLabels(["灯", "模块", "事项", "原因", "动作"])
        self.must.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.must.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.must.setMaximumHeight(180)
        root.addWidget(self.must)

        root.addWidget(QLabel("全集团决策清单（红→黄→绿）"))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["灯", "模块", "事项", "原因", "建议动作", "责任人"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.cellDoubleClicked.connect(self._open_row_module)
        root.addWidget(self.table, stretch=2)

        root.addWidget(QLabel("模块地图（双击决策行可跳转）"))
        self.mod_table = QTableWidget(0, 5)
        self.mod_table.setHorizontalHeaderLabels(["状态", "模块", "负责人", "一句话", "AI 帮决什么"])
        self.mod_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.mod_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.mod_table.cellDoubleClicked.connect(self._open_mod_row)
        self.mod_table.setMaximumHeight(220)
        root.addWidget(self.mod_table)

        self.reload()

    def _kpi(self, title: str, value: str) -> QWidget:
        box = QWidget()
        box.setStyleSheet("background:#F8FAFC; border:1px solid #E5E7EB; border-radius:8px;")
        lay = QVBoxLayout(box)
        t = QLabel(title)
        t.setStyleSheet("color:#374151; font-size:12px;")
        v = QLabel(value)
        v.setObjectName("kpi_val")
        v.setFont(QFont("PingFang SC", 14, QFont.Weight.DemiBold))
        lay.addWidget(t)
        lay.addWidget(v)
        return box

    def _set_kpi(self, box: QWidget, text: str) -> None:
        lab = box.findChild(QLabel, "kpi_val")
        if lab:
            lab.setText(text)

    def reload(self) -> None:
        try:
            raw = build_command_brief(self.cfg)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "司令台", f"生成简报失败：{e}")
            return
        from .access import redact_brief_for_viewer, session_from_cfg

        user = (session_from_cfg(self.cfg).get("user") or "").strip() or None
        self.brief = redact_brief_for_viewer(raw, user, self.cfg)
        b = self.brief
        redacted = bool(b.get("_redacted"))
        self._set_kpi(self.k_period, str(b.get("wage_label") or b.get("period") or "—"))
        self._set_kpi(self.k_pay, str(b.get("pay_date") or "—"))
        if redacted:
            self._set_kpi(self.k_gp, "财务内部")
            self._set_kpi(self.k_wage, "财务内部")
            self._set_kpi(self.k_cost, "财务内部")
        else:
            self._set_kpi(self.k_gp, f"{float(b.get('sales_gross_profit') or 0):,.0f}")
            self._set_kpi(self.k_wage, f"{float(b.get('wage_suggest_total') or 0):,.0f}")
            self._set_kpi(self.k_cost, f"{float(b.get('labor_cost_total') or 0):,.0f}")
        tl = b.get("traffic_lights") or {}
        self._set_kpi(self.k_lights, f"{tl.get('red', 0)} / {tl.get('yellow', 0)} / {tl.get('green', 0)}")
        note = b.get("_redact_note") or ""
        self.sub.setText(
            f"账期 {b.get('period')} · 发薪 {b.get('pay_date')} · "
            f"双击下方事项可跳到对应部门模块"
            + (f"\n{note}" if note else "")
        )
        self._fill_decisions(self.must, b.get("must_decide_today") or [])
        self._fill_decisions(self.table, b.get("decisions") or [], full=True)
        self._fill_modules()

    def _fill_decisions(self, table: QTableWidget, rows: list[dict[str, Any]], full: bool = False) -> None:
        cols = 6 if full else 5
        table.setColumnCount(cols)
        table.setRowCount(len(rows))
        for i, d in enumerate(rows):
            sev = str(d.get("severity") or "yellow")
            mid = str(d.get("module_id") or "")
            m = module_by_id(mid)
            mtitle = (m or {}).get("title") or mid
            vals = [
                SEVERITY_ZH.get(sev, sev),
                mtitle,
                str(d.get("title") or ""),
                str(d.get("reason") or ""),
            ]
            if full:
                vals += [str(d.get("action") or ""), str(d.get("owner") or "")]
            else:
                vals.append(str(d.get("action") or ""))
            for c, text in enumerate(vals):
                item = QTableWidgetItem(text)
                item.setBackground(SEVERITY_COLOR.get(sev, QColor("#FFF")))
                item.setData(Qt.ItemDataRole.UserRole, mid)
                table.setItem(i, c, item)

    def _fill_modules(self) -> None:
        from .access import can_view_module, session_from_cfg

        user = (session_from_cfg(self.cfg).get("user") or "").strip() or None
        mods = [m for m in MODULES if can_view_module(user, str(m["id"]), self.cfg)]
        self.mod_table.setRowCount(len(mods))
        for i, m in enumerate(mods):
            st = "已接通" if m.get("status") == "live" else "待喂数"
            ai = "；".join((m.get("ai_decisions") or [])[:2])
            for c, text in enumerate(
                [st, m["title"], m["owner"], m["one_liner"], ai]
            ):
                item = QTableWidgetItem(text)
                item.setData(Qt.ItemDataRole.UserRole, m["id"])
                if m.get("status") != "live":
                    item.setBackground(QColor("#F3F4F6"))
                self.mod_table.setItem(i, c, item)

    def _open_row_module(self, row: int, _col: int) -> None:
        item = self.table.item(row, 0)
        if not item or not self.on_open_module:
            return
        mid = item.data(Qt.ItemDataRole.UserRole)
        if mid:
            self.on_open_module(str(mid))

    def _open_mod_row(self, row: int, _col: int) -> None:
        item = self.mod_table.item(row, 0)
        if not item or not self.on_open_module:
            return
        mid = item.data(Qt.ItemDataRole.UserRole)
        if mid:
            self.on_open_module(str(mid))

    def save_brief(self) -> None:
        try:
            path = persist_brief(self.cfg, self.brief or None)
            QMessageBox.information(self, "已保存", f"决策简报已写入：\n{path}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "保存失败", str(e))


class SalesWarPage(QWidget):
    """销售作战：三产品线 + zzjt.net 询盘漏斗 + 人员毛利排行。"""

    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.zzjt_snap: dict[str, Any] = {}
        root = QVBoxLayout(self)
        title = QLabel("销售作战 · 三产品线 + 独立站")
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        root.addWidget(title)
        self.sub = QLabel("端子正常 · 绣花/包装要加强 · zzjt.net 询盘进指挥台")
        self.sub.setStyleSheet("color:#374151;")
        root.addWidget(self.sub)

        self.thesis = QLabel("")
        self.thesis.setWordWrap(True)
        self.thesis.setStyleSheet(
            "background:#FEF3C7; border:1px solid #F59E0B; border-radius:8px; padding:10px; color:#92400E;"
        )
        root.addWidget(self.thesis)

        # zzjt.net 融合条
        self.zzjt_banner = QLabel("zzjt.net：检测中…")
        self.zzjt_banner.setWordWrap(True)
        self.zzjt_banner.setStyleSheet(
            "background:#ECFDF5; border:1px solid #6EE7B7; border-radius:8px; padding:10px; color:#065F46;"
        )
        root.addWidget(self.zzjt_banner)

        self.reconcile_banner = QLabel("")
        self.reconcile_banner.setWordWrap(True)
        self.reconcile_banner.setStyleSheet(
            "background:#EEF2FF; border:1px solid #A5B4FC; border-radius:8px; padding:10px; color:#312E81;"
        )
        root.addWidget(self.reconcile_banner)

        zzjt_bar = QHBoxLayout()
        self.zzjt_sync_btn = QPushButton("刷新网站询盘")
        self.zzjt_sync_btn.clicked.connect(self.sync_zzjt)
        self.zzjt_open_btn = QPushButton("打开中文站")
        self.zzjt_open_btn.clicked.connect(self.open_zh_site)
        self.zzjt_admin_btn = QPushButton("打开后台询盘")
        self.zzjt_admin_btn.clicked.connect(self.open_admin_rfqs)
        zzjt_bar.addWidget(self.zzjt_sync_btn)
        zzjt_bar.addWidget(self.zzjt_open_btn)
        zzjt_bar.addWidget(self.zzjt_admin_btn)
        zzjt_bar.addStretch(1)
        root.addLayout(zzjt_bar)

        root.addWidget(QLabel("独立站漏斗（按产品线归类询盘）"))
        self.funnel_table = QTableWidget(0, 7)
        self.funnel_table.setHorizontalHeaderLabels(
            ["产品线", "询盘合计", "新询盘", "已报价", "已成单", "丢失", "样例单号"]
        )
        self.funnel_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.funnel_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.funnel_table.setMaximumHeight(160)
        root.addWidget(self.funnel_table)

        root.addWidget(QLabel("三线态势（总指挥看板）"))
        self.line_table = QTableWidget(0, 7)
        self.line_table.setHorizontalHeaderLabels(
            ["灯", "产品线", "基地/产能", "现状与机会", "负责人", "本周动作", "AI 帮决"]
        )
        self.line_table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.line_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.line_table.setMinimumHeight(160)
        root.addWidget(self.line_table)

        self.ali_lbl = QLabel("")
        self.ali_lbl.setWordWrap(True)
        self.ali_lbl.setStyleSheet(
            "background:#EFF6FF; border:1px solid #BFDBFE; border-radius:8px; padding:10px; color:#1E3A8A;"
        )
        root.addWidget(self.ali_lbl)

        bar = QHBoxLayout()
        btn = QPushButton("刷新销售榜")
        btn.clicked.connect(self.reload)
        save = QPushButton("保存三线作战备忘到资料库")
        save.clicked.connect(self.save_brief)
        bar.addWidget(btn)
        bar.addWidget(save)
        bar.addStretch(1)
        root.addLayout(bar)

        root.addWidget(QLabel("国内业务员毛利排行（可对照线负责人）"))
        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["排名", "姓名", "笔名", "毛利(元)", "毛利率%", "归属线"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.table.setAlternatingRowColors(True)
        root.addWidget(self.table, stretch=1)
        self.reload()

    def open_zh_site(self) -> None:
        import webbrowser

        webbrowser.open(zzjt_cfg(self.cfg).get("zh_home") or "https://zzjt.net/zh")

    def open_admin_rfqs(self) -> None:
        import webbrowser

        webbrowser.open(zzjt_cfg(self.cfg).get("admin_rfqs_url") or "https://zzjt.net/admin/rfqs")
        QMessageBox.information(
            self,
            "已打开网站后台",
            "浏览器已打开询盘后台。\n"
            "若还要登录：用公司独立站管理员账号即可。\n"
            "本页「刷新网站询盘」会自动把询盘数拉回指挥台，不必盯浏览器。",
        )

    def sync_zzjt(self) -> None:
        self.zzjt_banner.setText("正在拉取网站询盘…")
        self.zzjt_banner.repaint()
        try:
            snap = sync_zzjt_sales(self.cfg, force=True)
            self.zzjt_snap = snap
            self._render_zzjt(snap)
            tagged = len(snap.get("rfqs_tagged") or [])
            m = snap.get("metrics") or {}
            if snap.get("source") == "health_only" or (
                snap.get("error") and tagged == 0 and not m
            ):
                QMessageBox.information(
                    self,
                    "网站通了，询盘还没接到",
                    "网站本身正常，但还没接到后台账号，所以询盘数还是空的。\n"
                    "已经按公司默认账号配好本机权限的话，再点一次「刷新网站询盘」即可。\n\n"
                    + credentials_hint(self.cfg),
                )
            else:
                by = snap.get("by_line") or {}
                parts = []
                for lid in ("terminal", "embroidery", "packaging"):
                    b = by.get(lid) or {}
                    parts.append(f"{b.get('name') or lid} {b.get('rfq_total') or 0} 条")
                QMessageBox.information(
                    self,
                    "询盘已刷新",
                    f"已从网站拉回询盘 {tagged} 条。\n"
                    f"近30天：询盘 {m.get('rfqs30d', 0)} · 成单 {m.get('orders30d', 0)}\n"
                    + "；".join(parts),
                )
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "同步失败", "拉询盘失败，请稍后再试。\n" + str(e))

    def _render_zzjt(self, snap: dict[str, Any]) -> None:
        health = snap.get("health") or {}
        m = snap.get("metrics") or {}
        pipe = snap.get("pipeline") or {}
        ok = bool(health.get("all_gates_ok") or health.get("ok"))
        gate = "绿·网站正常" if ok else "红·网站异常"
        src = snap.get("source") or "—"
        updated = snap.get("updated_at") or "—"
        self.zzjt_banner.setText(
            f"zzjt.net（中文站）{gate} · 数据来源 {src} · 更新 {updated}\n"
            f"近30天：询盘 {m.get('rfqs30d', '—')} · 订单 {m.get('orders30d', '—')} · "
            f"转化 {m.get('conversionRate', '—')}% · GMV ${m.get('gmvUsd', '—')}\n"
            f"待确认询盘 {pipe.get('pendingConfirm', '—')} · 待付款 {pipe.get('pendingPayment', '—')} · "
            f"待发货 {pipe.get('pendingShip', '—')}　|　"
            f"分工：端子+包装走 zzjt.net，绣花走 rbjtglobal（后续同样接入）"
        )
        if not ok:
            self.zzjt_banner.setStyleSheet(
                "background:#FEE2E2; border:1px solid #FCA5A5; border-radius:8px; padding:10px; color:#991B1B;"
            )
        elif snap.get("source") in {"health_only"} or snap.get("error"):
            self.zzjt_banner.setStyleSheet(
                "background:#FEF3C7; border:1px solid #F59E0B; border-radius:8px; padding:10px; color:#92400E;"
            )
        else:
            self.zzjt_banner.setStyleSheet(
                "background:#ECFDF5; border:1px solid #6EE7B7; border-radius:8px; padding:10px; color:#065F46;"
            )

        by_line = snap.get("by_line") or {}
        order_ids = ["terminal", "packaging", "embroidery", "unknown"]
        rows = [by_line[i] for i in order_ids if i in by_line]
        self.funnel_table.setRowCount(len(rows))
        for i, b in enumerate(rows):
            samples = "、".join(str(x.get("rfq_no") or "") for x in (b.get("sample") or [])[:3])
            vals = [
                b.get("name"),
                b.get("rfq_total"),
                b.get("rfq_new"),
                b.get("rfq_quoted"),
                b.get("rfq_won"),
                b.get("rfq_lost"),
                samples or "—",
            ]
            for c, t in enumerate(vals):
                self.funnel_table.setItem(i, c, QTableWidgetItem(str(t)))

    def reload(self) -> None:
        brief = build_sales_line_brief()
        self.thesis.setText(
            "总判断：" + brief["thesis"] + "\n"
            "总指挥本周焦点：" + "；".join(brief["commander_focus"]) + "\n"
            "独立站：站 → RFQ → 24h报价 → 成单（与国内毛利排行分开看）"
        )
        self.ali_lbl.setText(ali_intl_summary())

        color = {"green": QColor("#DCFCE7"), "yellow": QColor("#FEF3C7"), "red": QColor("#FEE2E2")}
        zh = {"green": "绿", "yellow": "黄", "red": "红"}
        self.line_table.setRowCount(len(PRODUCT_LINES))
        for i, line in enumerate(PRODUCT_LINES):
            vals = [
                f"{zh.get(line['status'], '')} · {line.get('status_label', '')}",
                line["name"],
                f"{line.get('site', '')}\n{line.get('capacity', '')}",
                line.get("mode", ""),
                "、".join(line.get("owners") or []),
                "；".join((line.get("next_actions") or [])[:2]),
                (line.get("ai_decisions") or [""])[0],
            ]
            for c, t in enumerate(vals):
                item = QTableWidgetItem(t)
                item.setBackground(color.get(str(line.get("status")), QColor("#FFF")))
                self.line_table.setItem(i, c, item)

        # zzjt：缓存先显示；空漏斗或仅健康检查时，本机有账号则自动再拉
        snap = load_cached_snapshot(self.cfg)
        empty_funnel = True
        if snap:
            by = snap.get("by_line") or {}
            empty_funnel = (
                sum(
                    int((by.get(k) or {}).get("rfq_total") or 0)
                    for k in ("terminal", "embroidery", "packaging", "unknown")
                )
                == 0
            )
        if (not snap) or snap.get("source") == "health_only" or (
            empty_funnel and load_credentials(self.cfg)
        ):
            try:
                snap = sync_zzjt_sales(self.cfg, force=True)
            except Exception as e:  # noqa: BLE001
                if not snap:
                    self.zzjt_banner.setText(f"网站询盘暂未同步：{e}")
                    snap = None
        if snap:
            self.zzjt_snap = snap
            self._render_zzjt(snap)
        elif not str(self.zzjt_banner.text() or "").startswith("网站询盘"):
            self.zzjt_banner.setText("网站询盘暂未同步，点「刷新网站询盘」重试。")

        try:
            from .sales_daily_reconcile import load_latest

            rec = load_latest(self.cfg) or {}
            if rec:
                erp = rec.get("erp") or {}
                rep = rec.get("supervisor_report") or {}
                var = rec.get("variance") or {}
                draft = (erp.get("draft_orders") or [])
                draft_txt = ""
                if draft:
                    d0 = draft[0]
                    draft_txt = (
                        f"\n其中暂存单 {d0.get('no')} 约 {float(d0.get('amount') or 0):,.2f} 元"
                        "（已计入管家婆合计；去掉后仍高于主管汇报）"
                    )
                self.reconcile_banner.setText(
                    f"【营收核对 · 以管家婆为准】{rec.get('date')} {rec.get('product_line')}\n"
                    f"管家婆登记：{float(erp.get('revenue') or 0):,.2f} 元"
                    f"（{erp.get('order_count') or '—'} 单）\n"
                    f"{rep.get('reporter') or '主管'}汇报：{float(rep.get('revenue') or 0):,.2f} 元\n"
                    f"差额：{float(var.get('revenue_gap') or 0):,.2f} 元"
                    f"（约 {var.get('revenue_gap_pct') or '—'}%）"
                    f"{draft_txt}"
                )
                gap = float(var.get("revenue_gap") or 0)
                if abs(gap) >= 10000:
                    self.reconcile_banner.setStyleSheet(
                        "background:#FEE2E2; border:1px solid #FCA5A5; border-radius:8px; padding:10px; color:#991B1B;"
                    )
                elif abs(gap) >= 1000:
                    self.reconcile_banner.setStyleSheet(
                        "background:#FEF3C7; border:1px solid #F59E0B; border-radius:8px; padding:10px; color:#92400E;"
                    )
                else:
                    self.reconcile_banner.setStyleSheet(
                        "background:#ECFDF5; border:1px solid #6EE7B7; border-radius:8px; padding:10px; color:#065F46;"
                    )
            else:
                self.reconcile_banner.setText("暂无管家婆 vs 主管日报核对记录。")
        except Exception as e:  # noqa: BLE001
            self.reconcile_banner.setText(f"营收核对暂不可用：{e}")

        d = sales_dir(self.cfg)
        files = sorted(d.glob("????-??.json"), reverse=True)
        if not files:
            self.sub.setText("国内毛利表还没有。网站询盘区可先用。")
            self.table.setRowCount(0)
            return
        period, rows = load_period_json(files[0], self.cfg)
        self.sub.setText(
            f"国内账期 {period} · {len(rows)} 人 · 端子绿 / 绣花黄 / 包装黄 · 文件 {files[0].name}"
        )
        line_name = {x["id"]: x["short"] for x in PRODUCT_LINES}
        self.table.setRowCount(len(rows))
        for i, r in enumerate(rows):
            name = str(r.get("person_name") or "")
            lid = owner_to_line(name)
            vals = [
                str(r.get("rank") or i + 1),
                name,
                str(r.get("pen_name") or ""),
                f"{float(r.get('gross_profit') or 0):,.2f}",
                f"{float(r.get('margin_pct') or 0):.2f}",
                line_name.get(lid or "", "—"),
            ]
            for c, t in enumerate(vals):
                item = QTableWidgetItem(t)
                if float(r.get("margin_pct") or 0) < 20:
                    item.setBackground(QColor("#FEF3C7"))
                self.table.setItem(i, c, item)

    def save_brief(self) -> None:
        import json
        from pathlib import Path

        hub = Path(self.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        out = hub / "销售贡献" / "三产品线作战.json"
        out.parent.mkdir(parents=True, exist_ok=True)
        payload = build_sales_line_brief()
        payload["zzjt"] = {
            "updated_at": (self.zzjt_snap or {}).get("updated_at"),
            "metrics": (self.zzjt_snap or {}).get("metrics"),
            "source": (self.zzjt_snap or {}).get("source"),
        }
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        QMessageBox.information(self, "已保存", f"已写入：\n{out}\n说明文档：销售三线作战.md")



class OrgTalentPage(QWidget):
    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        root = QVBoxLayout(self)
        title = QLabel("组织人才")
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        root.addWidget(title)
        root.addWidget(QLabel("任职 · 多岗津贴 · 备份风险。难点：一人多岗贵不贵、关键岗有没有备份。"))
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(["姓名", "任职岗位", "月岗位津贴", "备注"])
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        root.addWidget(self.table, stretch=1)
        rates = QLabel("岗位单价：" + "；".join(f"{k} {int(v)}" for k, v in ROLE_RATES.items()))
        rates.setWordWrap(True)
        rates.setStyleSheet("color:#374151;")
        root.addWidget(rates)
        self.reload()

    def reload(self) -> None:
        names = sorted(APPOINTMENTS.keys())
        self.table.setRowCount(len(names))
        for i, name in enumerate(names):
            d = role_allowance_detail(name)
            note_parts: list[str] = []
            if d.get("note"):
                note_parts.append(str(d["note"]))
            if len(d["roles"]) >= 2:
                note_parts.append("多岗")
            if d["role_allowance"] >= 5000:
                note_parts.append("高津贴需对账")
            note = " · ".join(note_parts)
            for c, t in enumerate([name, d["roles_text"], f"{d['role_allowance']:.0f}", note]):
                item = QTableWidgetItem(t)
                if d["role_allowance"] >= 5000:
                    item.setBackground(QColor("#FEF3C7"))
                self.table.setItem(i, c, item)


class ModuleSeedPage(QWidget):
    """采购/仓储/生产/运营等待喂数模块。"""

    def __init__(self, cfg: dict[str, Any], module_id: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.module_id = module_id
        m = module_by_id(module_id) or {}
        root = QVBoxLayout(self)
        title = QLabel(str(m.get("title") or module_id))
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        root.addWidget(title)
        root.addWidget(QLabel(f"负责人：{m.get('owner', '')}"))
        root.addWidget(QLabel(str(m.get("one_liner") or "")))

        pain = QTextEdit()
        pain.setReadOnly(True)
        pain.setMaximumHeight(120)
        pain.setPlainText("部门难点：\n- " + "\n- ".join(m.get("pain_points") or []))
        root.addWidget(pain)

        ai = QTextEdit()
        ai.setReadOnly(True)
        ai.setMaximumHeight(120)
        ai.setPlainText("交给 AI 帮你拍板的问题：\n- " + "\n- ".join(m.get("ai_decisions") or []))
        root.addWidget(ai)

        folder = {"supply": "采购", "warehouse": "仓储", "production": "生产", "ops": "运营"}.get(
            module_id, module_id
        )
        hub = Path(cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
        path = hub / "部门台账" / folder
        path.mkdir(parents=True, exist_ok=True)
        readme = path / "放这里.txt"
        if not readme.exists():
            readme.write_text(
                f"把「{m.get('title')}」的周报、Excel、交期表拖到本文件夹。\n"
                f"泽众智管司令台会自动纳入决策简报。\n"
                f"负责人：{m.get('owner')}\n",
                encoding="utf-8",
            )
        hint = QLabel(f"喂数目录（已建好）：\n{path}")
        hint.setWordWrap(True)
        hint.setStyleSheet("background:#F8FAFC; padding:10px; border:1px solid #E5E7EB;")
        root.addWidget(hint)

        if module_id == "production":
            from .access import PRODUCTION_BLOCKS

            for block in PRODUCTION_BLOCKS:
                (path / block).mkdir(parents=True, exist_ok=True)
            prod_hint = QLabel(
                "生产部三块（资料分开放）：\n"
                + "\n".join(f"· {path / b}" for b in PRODUCTION_BLOCKS)
            )
            prod_hint.setWordWrap(True)
            prod_hint.setStyleSheet("color:#1E3A8A; padding:8px;")
            root.addWidget(prod_hint)

        if module_id == "warehouse":
            from .graspishop_bridge import api_status, export_dir

            g = QLabel(
                "管家婆库存：把导出的「库存.xlsx」放进「部门台账/管家婆导出/」，"
                "再到资金风控点「吸收管家婆导出」。\n"
                + api_status(cfg)
                + f"\n导出目录：{export_dir(cfg)}"
            )
            g.setWordWrap(True)
            g.setStyleSheet("color:#1E3A8A; padding:8px;")
            root.addWidget(g)
            btn = QPushButton("打开管家婆导出文件夹")
            btn.clicked.connect(lambda: __import__("subprocess").run(["open", str(export_dir(cfg))], check=False))
            root.addWidget(btn)
            abs_btn = QPushButton("立即吸收管家婆导出")
            abs_btn.clicked.connect(self._absorb_grasp)
            root.addWidget(abs_btn)

        root.addStretch(1)

    def _absorb_grasp(self) -> None:
        from .graspishop_bridge import absorb_graspishop_exports, api_status

        try:
            snap = absorb_graspishop_exports(self.cfg)
            QMessageBox.information(
                self,
                "已吸收",
                f"{api_status(self.cfg)}\n库存行 {snap.get('counts', {}).get('inventory', 0)} · "
                f"见 部门台账/仓储/管家婆库存摘要.json",
            )
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "失败", str(e))


class CashRiskPage(QWidget):
    """资金风控 · 六公司现金/承兑/应收/应付（财务维护，审计可看）。"""

    def __init__(self, cfg: dict[str, Any], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self._editable = True
        root = QVBoxLayout(self)
        title = QLabel("资金风控 · 六公司资金台账")
        title.setFont(QFont("PingFang SC", 18, QFont.Weight.Bold))
        title.setStyleSheet("color:#111827;")
        root.addWidget(title)
        tip = QLabel(
            "财务部维护「截至此刻」各公司：现金、承兑、应收账款、应付账款。\n"
            "公司：润邦 · 泽众 · 泽连 · 港源绣花 · 东莞泽众 · 爱习。"
            "委外审计/总办可随时查看；发薪缺口按现金合计测算（承兑另列，不直接当现金）。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet("color:#1F2937; font-size:13px;")
        root.addWidget(tip)

        kpi = QHBoxLayout()
        self.k_light = self._kpi("健康灯", "—")
        self.k_liquid = self._kpi("现金合计", "—")
        self.k_acc = self._kpi("承兑合计", "—")
        self.k_ar = self._kpi("应收合计", "—")
        self.k_ap = self._kpi("应付合计", "—")
        self.k_gap = self._kpi("发薪缺口", "—")
        for w in (self.k_light, self.k_liquid, self.k_acc, self.k_ar, self.k_ap, self.k_gap):
            kpi.addWidget(w)
        root.addLayout(kpi)

        asof_row = QHBoxLayout()
        asof_lbl = QLabel("统计截止日")
        asof_lbl.setStyleSheet("color:#111827; font-weight:600;")
        asof_row.addWidget(asof_lbl)
        from PyQt6.QtWidgets import QLineEdit

        self.as_of = QLineEdit()
        self.as_of.setMaximumWidth(140)
        self.as_of.setStyleSheet("color:#111827;")
        asof_row.addWidget(self.as_of)
        asof_row.addStretch(1)
        root.addLayout(asof_row)

        head = QLabel("各公司账户（单位：元）—— 点格子改数，改完点保存")
        head.setStyleSheet("color:#111827; font-weight:700; margin-top:6px;")
        root.addWidget(head)

        self.co_table = QTableWidget(0, 6)
        self.co_table.setHorizontalHeaderLabels(
            ["公司", "全称", "现金", "承兑", "应收账款", "应付账款"]
        )
        self.co_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.ResizeToContents)
        self.co_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        for c in range(2, 6):
            self.co_table.horizontalHeader().setSectionResizeMode(c, QHeaderView.ResizeMode.Stretch)
        self.co_table.setMinimumHeight(220)
        self.co_table.setStyleSheet(
            "QTableWidget { color:#111827; gridline-color:#D1D5DB; }"
            "QHeaderView::section { color:#111827; font-weight:700; background:#F3F4F6; }"
        )
        root.addWidget(self.co_table)

        extra = QHBoxLayout()
        left = QVBoxLayout()
        right = QVBoxLayout()
        self.fields: dict[str, Any] = {}
        specs = [
            ("cash_on_hand", "集团备用金（另计）", True),
            ("payroll_reserve", "已预留发薪资金", True),
            ("social_due", "社保等刚性待付", True),
            ("expected_inflow_7d", "未来7天预计回款", True),
            ("expected_outflow_7d", "未来7天预计支出", True),
        ]
        for i, (key, label, _is_num) in enumerate(specs):
            row = QHBoxLayout()
            lab = QLabel(label)
            lab.setStyleSheet("color:#111827;")
            row.addWidget(lab)
            from PyQt6.QtWidgets import QDoubleSpinBox

            w = QDoubleSpinBox()
            w.setRange(-1_000_000_000, 1_000_000_000)
            w.setDecimals(2)
            w.setSingleStep(1000)
            w.setMaximumWidth(180)
            w.setStyleSheet("color:#111827;")
            row.addWidget(w)
            row.addStretch(1)
            self.fields[key] = w
            (left if i < 3 else right).addLayout(row)
        extra.addLayout(left)
        extra.addLayout(right)
        root.addLayout(extra)

        note_lbl = QLabel("备注")
        note_lbl.setStyleSheet("color:#111827; font-weight:600;")
        root.addWidget(note_lbl)
        self.notes = QTextEdit()
        self.notes.setMaximumHeight(60)
        self.notes.setStyleSheet("color:#111827;")
        root.addWidget(self.notes)

        bar = QHBoxLayout()
        self.save_btn = QPushButton("保存六公司台账")
        self.save_btn.setMinimumHeight(40)
        self.save_btn.setStyleSheet(
            "QPushButton { background:#1D4ED8; color:white; font-weight:600; border-radius:8px; }"
        )
        self.save_btn.clicked.connect(self.save_metrics)
        refresh = QPushButton("刷新")
        refresh.clicked.connect(self.reload)
        open_dir = QPushButton("打开财务台账文件夹")
        open_dir.clicked.connect(self.open_finance_dir)
        abs_g = QPushButton("吸收管家婆导出")
        abs_g.clicked.connect(self.absorb_graspishop)
        bar.addWidget(self.save_btn)
        bar.addWidget(refresh)
        bar.addWidget(open_dir)
        bar.addWidget(abs_g)
        bar.addStretch(1)
        root.addLayout(bar)

        self.edit_hint = QLabel("")
        self.edit_hint.setStyleSheet("color:#B45309; font-weight:600;")
        root.addWidget(self.edit_hint)

        self.body = QTextEdit()
        self.body.setReadOnly(True)
        self.body.setStyleSheet("color:#111827;")
        root.addWidget(self.body, stretch=1)
        self.reload()

    def _kpi(self, title: str, value: str) -> QWidget:
        box = QWidget()
        box.setStyleSheet("background:#F8FAFC; border:1px solid #E5E7EB; border-radius:8px;")
        lay = QVBoxLayout(box)
        t = QLabel(title)
        t.setStyleSheet("color:#1F2937; font-size:12px; font-weight:600;")
        v = QLabel(value)
        v.setObjectName("kpi_val")
        v.setStyleSheet("color:#111827;")
        v.setFont(QFont("PingFang SC", 14, QFont.Weight.DemiBold))
        lay.addWidget(t)
        lay.addWidget(v)
        return box

    def _set_kpi(self, box: QWidget, text: str) -> None:
        lab = box.findChild(QLabel, "kpi_val")
        if lab:
            lab.setText(text)

    def open_finance_dir(self) -> None:
        import subprocess

        from .cashflow import finance_dir

        subprocess.run(["open", str(finance_dir(self.cfg))], check=False)

    def absorb_graspishop(self) -> None:
        from .graspishop_bridge import absorb_graspishop_exports, api_status, export_dir

        try:
            snap = absorb_graspishop_exports(self.cfg)
            QMessageBox.information(
                self,
                "管家婆已吸收",
                f"{api_status(self.cfg)}\n\n"
                f"文件：{len(snap.get('files') or [])} 个\n"
                f"库存行：{snap.get('counts', {}).get('inventory', 0)}\n"
                f"回填现金流：{snap.get('cash_patch') or '无（请导出余额/应收应付）'}\n\n"
                f"导出目录：\n{export_dir(self.cfg)}\n\n"
                "提示：六公司分列请财务在本页表格核对后保存。",
            )
            self.reload()
        except Exception as e:  # noqa: BLE001
            QMessageBox.warning(self, "吸收失败", str(e))

    def _collect(self) -> dict[str, Any]:
        from PyQt6.QtWidgets import QDoubleSpinBox

        from .cashflow import empty_company_row

        companies = []
        for r in range(self.co_table.rowCount()):
            id_item = self.co_table.item(r, 0)
            cid = (id_item.text() if id_item else "").strip()
            if not cid:
                continue
            row = empty_company_row(cid)
            full_item = self.co_table.item(r, 1)
            if full_item and full_item.text().strip():
                row["full"] = full_item.text().strip()
            for col, key in enumerate(("cash", "acceptance", "receivables", "payables"), start=2):
                it = self.co_table.item(r, col)
                try:
                    row[key] = float((it.text() if it else "0").replace(",", "") or 0)
                except ValueError:
                    row[key] = 0.0
            companies.append(row)

        data: dict[str, Any] = {"companies": companies, "as_of": self.as_of.text().strip()}
        for k, w in self.fields.items():
            if isinstance(w, QDoubleSpinBox):
                data[k] = float(w.value())
        data["notes"] = self.notes.toPlainText().strip()
        return data

    def save_metrics(self) -> None:
        from .access import session_from_cfg
        from .cashflow import can_edit_cashflow, save_cashflow

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        if not can_edit_cashflow(user):
            QMessageBox.warning(self, "只读", "当前账号为查看权限。请财务同事维护数字后保存。")
            return
        path = save_cashflow(self._collect(), self.cfg, user=user)
        QMessageBox.information(self, "已保存", f"六公司资金台账已写入：\n{path}")
        self.reload()

    def reload(self) -> None:
        from PyQt6.QtWidgets import QDoubleSpinBox

        from .access import session_from_cfg
        from .cashflow import analyze_cashflow, can_edit_cashflow, load_cashflow
        from .decision_engine import build_command_brief

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        self._editable = can_edit_cashflow(user)
        self.save_btn.setEnabled(self._editable)
        self.co_table.setEditTriggers(
            QAbstractItemView.EditTrigger.AllEditTriggers
            if self._editable
            else QAbstractItemView.EditTrigger.NoEditTriggers
        )
        for w in self.fields.values():
            w.setEnabled(self._editable)
        self.as_of.setReadOnly(not self._editable)
        self.notes.setReadOnly(not self._editable)
        self.edit_hint.setText(
            "" if self._editable else "你当前是查看模式（委外审计/非财务岗）。数字由财务部维护。"
        )

        m = load_cashflow(self.cfg)
        self.as_of.setText(str(m.get("as_of") or ""))
        companies = m.get("companies") or []
        self.co_table.setRowCount(len(companies))
        for i, co in enumerate(companies):
            vals = [
                co.get("id") or "",
                co.get("full") or co.get("name") or "",
                f"{float(co.get('cash') or 0):,.2f}",
                f"{float(co.get('acceptance') or 0):,.2f}",
                f"{float(co.get('receivables') or 0):,.2f}",
                f"{float(co.get('payables') or 0):,.2f}",
            ]
            for c, t in enumerate(vals):
                item = QTableWidgetItem(t)
                if c == 0:
                    item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEditable)
                self.co_table.setItem(i, c, item)

        for k, w in self.fields.items():
            if isinstance(w, QDoubleSpinBox):
                w.setValue(float(m.get(k) or 0))
        self.notes.setPlainText(str(m.get("notes") or ""))

        brief = build_command_brief(self.cfg)
        wage = float(brief.get("wage_suggest_total") or 0)
        pay_date = str(brief.get("pay_date") or "")
        a = analyze_cashflow(m, wage_suggest=wage, pay_date=pay_date)

        self._set_kpi(self.k_light, a["light_zh"])
        self._set_kpi(self.k_liquid, f"{a['liquid']:,.0f}")
        self._set_kpi(self.k_acc, f"{a.get('acceptance_total') or 0:,.0f}")
        self._set_kpi(self.k_ar, f"{a.get('receivables') or 0:,.0f}")
        self._set_kpi(self.k_ap, f"{a.get('payables') or 0:,.0f}")
        gap = a["payroll_gap"]
        self._set_kpi(self.k_gap, f"{gap:,.0f}" if gap > 0 else "充足")

        lines = [
            f"统计截止：{a.get('as_of')} · 建议发薪日：{pay_date}",
            f"建议发薪合计：{wage:,.2f} 元 · 发薪所需（含社保）：{a['payroll_need']:,.2f} 元",
            f"现金合计：{a['liquid']:,.2f} · 承兑合计：{a.get('acceptance_total') or 0:,.2f} · 营运资金：{a['working_capital']:,.2f}",
            "",
            "分公司一览：",
        ]
        for co in a.get("companies") or companies:
            lines.append(
                f"· {co.get('id')}（{co.get('full') or ''}）"
                f"  现金 {float(co.get('cash') or 0):,.0f}"
                f" / 承兑 {float(co.get('acceptance') or 0):,.0f}"
                f" / 应收 {float(co.get('receivables') or 0):,.0f}"
                f" / 应付 {float(co.get('payables') or 0):,.0f}"
            )
        lines += ["", "建议：", *[f"· {x}" for x in a["advice"]], "", "资金相关决策："]
        for d in brief.get("decisions") or []:
            if d.get("module_id") in {"cash", "payroll"}:
                lines.append(
                    f"[{SEVERITY_ZH.get(d.get('severity'), d.get('severity'))}] {d.get('title')}\n"
                    f"  原因：{d.get('reason')}\n"
                    f"  动作：{d.get('action')} · {d.get('owner')}"
                )
        upd = m.get("updated_at") or ""
        by = m.get("updated_by") or ""
        if upd:
            lines += ["", f"上次更新：{upd}" + (f" · {by}" if by else "")]
        self.body.setPlainText("\n".join(lines))

