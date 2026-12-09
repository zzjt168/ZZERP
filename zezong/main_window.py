from __future__ import annotations

from datetime import date
from pathlib import Path
from typing import Any

from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PyQt6.QtCore import QThread, pyqtSignal
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QComboBox,
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
    QHeaderView,
    QTabWidget,
)

from .analyzer import ReportAnalyzer
from .db import Database
from .local_llm_client import LocalLlmClient as OmlxClient
from .scoring import score_people
from .salary_import import load_salary_file
from .payroll import default_salary_period, merge_scores_with_salary


class AnalyzeWorker(QThread):
    finished_ok = pyqtSignal(list, str)
    failed = pyqtSignal(str)

    def __init__(self, cfg: dict[str, Any], text: str) -> None:
        super().__init__()
        self.cfg = cfg
        self.text = text

    def run(self) -> None:
        try:
            analyzer = ReportAnalyzer(self.cfg)
            rows, msg = analyzer.analyze(self.text)
            self.finished_ok.emit(rows, msg)
        except Exception as e:  # noqa: BLE001
            self.failed.emit(str(e))


class MainWindow(QMainWindow):
    def __init__(self, cfg: dict[str, Any]) -> None:
        super().__init__()
        self.cfg = cfg
        self.db = Database(cfg["database_path"])
        self.worker: AnalyzeWorker | None = None
        self.last_scores: list[dict[str, Any]] = []

        ui = cfg.get("ui") or {}
        self.setWindowTitle(cfg.get("app_name") or "泽众智管")
        self.resize(int(ui.get("window_width", 1280)), int(ui.get("window_height", 860)))

        root = QWidget()
        root.setStyleSheet("background:#F3F4F6;")
        self.setCentralWidget(root)
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        # 顶栏：深蓝底 + 白字（对比够；不依赖全局渐变 QSS）
        from .brand import BRAND_MAC_SUB, BRAND_NAME

        top_frame = QFrame()
        top_frame.setObjectName("zzTopBar")
        top_frame.setStyleSheet(
            """
            QFrame#zzTopBar {
                background-color: #1E3A8A;
                border: none;
                border-bottom: 1px solid #1E3A8A;
            }
            QFrame#zzTopBar QLabel {
                color: #FFFFFF;
                background: transparent;
            }
            QFrame#zzTopBar QPushButton {
                background: rgba(255,255,255,0.18);
                color: #FFFFFF;
                border: 1px solid rgba(255,255,255,0.45);
                border-radius: 6px;
                padding: 6px 12px;
                font-weight: 600;
            }
            QFrame#zzTopBar QPushButton:hover {
                background: rgba(255,255,255,0.28);
            }
            QFrame#zzTopBar QDateEdit {
                background: #FFFFFF;
                color: #111827;
                border: 1px solid #E5E7EB;
                border-radius: 4px;
                padding: 2px 6px;
                min-height: 26px;
            }
            """
        )
        top = QHBoxLayout(top_frame)
        top.setContentsMargins(16, 10, 16, 10)
        brand = QLabel(f"{BRAND_NAME} · {BRAND_MAC_SUB}")
        brand.setFont(QFont("PingFang SC", 14, QFont.Weight.Bold))
        brand.setStyleSheet("color:#FFFFFF; font-weight:700;")
        top.addWidget(brand)
        self.status_lbl = QLabel("oMLX: 检测中…")
        self.status_lbl.setStyleSheet("color:#F8FAFC; font-weight:500;")
        self.refresh_btn = QPushButton("检测 oMLX")
        self.refresh_btn.clicked.connect(self.refresh_omlx)
        top.addWidget(self.status_lbl, stretch=1)
        self.back_erp_btn = QPushButton("← 返回进销存")
        self.back_erp_btn.clicked.connect(lambda: self.open_module("erp"))
        self.back_erp_btn.hide()
        top.addWidget(self.back_erp_btn)
        top.addWidget(self.refresh_btn)

        date_lbl = QLabel("汇报日期")
        date_lbl.setStyleSheet("color:#FFFFFF;")
        top.addWidget(date_lbl)
        self.date_edit = QDateEdit()
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDate(date.today())
        top.addWidget(self.date_edit)

        self.user_lbl = QLabel("")
        self.user_lbl.setStyleSheet("color:#FFFFFF; font-weight:700;")
        top.addWidget(self.user_lbl)
        self.switch_user_btn = QPushButton("切换账号")
        self.switch_user_btn.clicked.connect(self.switch_user)
        top.addWidget(self.switch_user_btn)
        from .auth_passwords import passwords_enabled

        if passwords_enabled(cfg):
            self.change_pwd_btn = QPushButton("修改密码")
            self.change_pwd_btn.clicked.connect(self.change_password)
            top.addWidget(self.change_pwd_btn)
            self.reset_pwd_btn = QPushButton("重置他人密码")
            self.reset_pwd_btn.clicked.connect(self.reset_others_password)
            top.addWidget(self.reset_pwd_btn)
        layout.addWidget(top_frame)

        # ERP-first：管家婆深色侧栏即主导航；旧浅色模块列表隐藏
        body_wrap = QWidget()
        body = QHBoxLayout(body_wrap)
        body.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(body_wrap, stretch=1)

        self.nav = QListWidget()
        self.nav.setObjectName("zzNav")
        self.nav.hide()  # 管家婆架构下不再用旧工作台导航

        self.stack = QStackedWidget()
        body.addWidget(self.stack, stretch=1)

        from .command_ui import (
            CashRiskPage,
            CommandCenterPage,
            ModuleSeedPage,
            OrgTalentPage,
            SalesWarPage,
        )
        from .dashboard import DashboardPage
        from .erp_ui import ErpPage
        from .home_grid_ui import HomeGridPage
        from .report_ui import ReportPage
        from .seal_stamp_ui import SealStampPage
        from .todo_ui import TodoPage

        self._module_titles: dict[str, str] = {}
        self.module_index: dict[str, int] = {}
        self._nav_order: list[str] = []

        def add_module(module_id: str, title: str, widget: QWidget) -> None:
            idx = self.stack.addWidget(widget)
            self.module_index[module_id] = idx
            self._module_titles[module_id] = title

        # 主壳 = 管家婆 ERP；智管模块挂在侧栏「短信」之后
        self.erp_page = ErpPage(cfg, on_open_smart=self.open_module)
        add_module("erp", "进销存", self.erp_page)

        self.home_page = HomeGridPage(cfg, on_open_module=self.open_module)
        add_module("home", "工作台", self.home_page)
        self.report_page = ReportPage(cfg)
        add_module("report", "工作汇报", self.report_page)
        self.todo_page = TodoPage(cfg)
        add_module("todo", "我的待办", self.todo_page)

        self.command_page = CommandCenterPage(cfg, on_open_module=self.open_module)
        add_module("command", "司令台", self.command_page)

        # 人效薪酬模块 = 原仪表盘 + 汇报分析
        payroll_wrap = QWidget()
        payroll_l = QVBoxLayout(payroll_wrap)
        payroll_l.setContentsMargins(0, 0, 0, 0)
        self.tabs = QTabWidget()
        payroll_l.addWidget(self.tabs)
        self.dashboard = DashboardPage(cfg)
        self.tabs.addTab(self.dashboard, "仪表盘 · 全员薪资结构")

        analyze_page = QWidget()
        analyze_l = QVBoxLayout(analyze_page)
        splitter = QSplitter()
        analyze_l.addWidget(splitter, stretch=1)

        # left: input
        left = QWidget()
        left_l = QVBoxLayout(left)
        left_l.addWidget(QLabel("粘贴微信群汇报原文"))
        self.input = QTextEdit()
        self.input.setPlaceholderText(
            "打开微信群 → 把今天的工作汇报拖选复制 → 粘到这里。\n"
            "支持格式：\n林凤娟工作汇报2026.7.23\n1、……\n2、……\n\n"
            "群里发过的 Excel/Word 汇报，点「捞微信汇报」自动进资料库。"
        )
        self.input.setFont(QFont("Menlo", 12))
        left_l.addWidget(self.input, stretch=1)

        btn_row = QHBoxLayout()
        self.analyze_btn = QPushButton("开始分析")
        self.analyze_btn.setMinimumHeight(40)
        self.analyze_btn.clicked.connect(self.on_analyze)
        self.load_demo_btn = QPushButton("填入示例")
        self.load_demo_btn.clicked.connect(self.fill_demo)
        self.clip_btn = QPushButton("剪贴板入库")
        self.clip_btn.clicked.connect(self.ingest_clipboard)
        self.harvest_btn = QPushButton("捞微信汇报")
        self.harvest_btn.clicked.connect(self.harvest_wechat)
        self.import_salary_btn = QPushButton("导入薪资表")
        self.import_salary_btn.clicked.connect(self.import_salary)
        self.open_sheet_btn = QPushButton("打开企微薪资表")
        self.open_sheet_btn.clicked.connect(self.open_wecom_sheet)
        self.absorb_btn = QPushButton("吸收资料库")
        self.absorb_btn.clicked.connect(self.absorb_hub)
        self.monthly_btn = QPushButton("月度结算")
        self.monthly_btn.clicked.connect(self.run_monthly)
        self.orch_btn = QPushButton("全盘统筹")
        self.orch_btn.clicked.connect(self.run_orchestrate)
        btn_row.addWidget(self.analyze_btn)
        btn_row.addWidget(self.load_demo_btn)
        btn_row.addWidget(self.clip_btn)
        btn_row.addWidget(self.harvest_btn)
        btn_row.addWidget(self.import_salary_btn)
        btn_row.addWidget(self.open_sheet_btn)
        btn_row.addWidget(self.absorb_btn)
        btn_row.addWidget(self.monthly_btn)
        btn_row.addWidget(self.orch_btn)
        left_l.addLayout(btn_row)
        self.msg_lbl = QLabel("")
        left_l.addWidget(self.msg_lbl)
        splitter.addWidget(left)

        # right: results
        right = QWidget()
        right_l = QVBoxLayout(right)
        right_l.addWidget(QLabel("人效 / 奖金 / 风险建议"))
        self.table = QTableWidget(0, 11)
        self.table.setHorizontalHeaderLabels(
            ["姓名", "底薪", "工时", "产出", "人效", "综合分", "建议奖金", "占底薪%", "每千元人效", "风险", "建议"]
        )
        self.table.setAlternatingRowColors(True)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        right_l.addWidget(self.table, stretch=2)

        self.figure = Figure(figsize=(5, 2.8))
        self.canvas = FigureCanvas(self.figure)
        right_l.addWidget(self.canvas, stretch=1)
        splitter.addWidget(right)
        splitter.setSizes([520, 760])

        self.tabs.addTab(analyze_page, "汇报分析")
        self.tabs.setCurrentIndex(0)
        add_module("payroll", "人效薪酬", payroll_wrap)

        self.sales_page = SalesWarPage(cfg)
        add_module("sales", "销售作战", self.sales_page)
        self.seal_page = SealStampPage(cfg)
        add_module("seal", "合同盖章", self.seal_page)
        self.org_page = OrgTalentPage(cfg)
        add_module("org", "组织人才", self.org_page)
        add_module("supply", "采购供应链", ModuleSeedPage(cfg, "supply"))
        add_module("warehouse", "仓储物流", ModuleSeedPage(cfg, "warehouse"))
        add_module("production", "生产交付", ModuleSeedPage(cfg, "production"))
        add_module("ops", "运营增长", ModuleSeedPage(cfg, "ops"))
        self.cash_page = CashRiskPage(cfg)
        add_module("cash", "资金风控", self.cash_page)

        self.nav.currentRowChanged.connect(self._on_nav_changed)
        self.rebuild_nav()
        self._refresh_user_badge()

        self.refresh_omlx()
        try:
            from .access import can_view_module, session_from_cfg

            user = (session_from_cfg(self.cfg).get("user") or "").strip() or None
            if can_view_module(user, "payroll", self.cfg):
                self.dashboard.reload()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.command_page.reload()
        except Exception:  # noqa: BLE001
            pass

        # 全应用表格：内容被截断时，鼠标悬停看全文
        from .ui_tips import set_label_tip, wire_widget_tree

        wire_widget_tree(self)
        set_label_tip(self.user_lbl, self.user_lbl.text())
        if self.status_lbl.text():
            self.status_lbl.setToolTip(self.status_lbl.text())

    def rebuild_nav(self) -> None:
        from .access import can_view_module, session_from_cfg

        user = (session_from_cfg(self.cfg).get("user") or "").strip() or None
        # ERP-first：默认进销存壳；智管模块由 ERP 侧栏打开
        order = [
            "erp",
            "home",
            "todo",
            "report",
            "command",
            "payroll",
            "sales",
            "seal",
            "org",
            "supply",
            "warehouse",
            "production",
            "ops",
            "cash",
        ]
        self._nav_order = []
        for mid in order:
            if mid not in self.module_index:
                continue
            if mid not in {"erp", "home"} and not can_view_module(user, mid, self.cfg):
                continue
            self._nav_order.append(mid)
        if "erp" in self.module_index:
            self.stack.setCurrentIndex(self.module_index["erp"])
            try:
                self.erp_page.reload()
            except Exception:  # noqa: BLE001
                pass
        elif self._nav_order:
            self.open_module(self._nav_order[0])

    def _on_nav_changed(self, row: int) -> None:
        if row < 0 or row >= len(self._nav_order):
            return
        mid = self._nav_order[row]
        idx = self.module_index.get(mid)
        if idx is not None:
            self.stack.setCurrentIndex(idx)
        if mid == "home":
            try:
                self.home_page.reload()
            except Exception:  # noqa: BLE001
                pass
        if mid == "report":
            try:
                self.report_page.reload_recent()
            except Exception:  # noqa: BLE001
                pass
        if mid == "todo":
            try:
                self.todo_page.reload()
            except Exception:  # noqa: BLE001
                pass

    def _refresh_user_badge(self) -> None:
        from .access import session_from_cfg

        sess = session_from_cfg(self.cfg)
        user = sess.get("user") or "未登录"
        dept = sess.get("dept_label") or ""
        fin = "·财务权限" if sess.get("finance") else "·无财务权限"
        self.user_lbl.setText(f"{user}（{dept}{fin}）")
        self.user_lbl.setToolTip(self.user_lbl.text())

    def switch_user(self) -> None:
        from .login_dialog import ensure_login

        access = dict(self.cfg.get("access") or {})
        prev_auto = access.get("auto_login")
        access["auto_login"] = False
        self.cfg["access"] = access
        ok = ensure_login(self.cfg, self)
        access = dict(self.cfg.get("access") or {})
        access["auto_login"] = prev_auto
        self.cfg["access"] = access
        if not ok:
            return
        self.rebuild_nav()
        self._refresh_user_badge()
        try:
            from .config import save_config

            save_config(self.cfg)
        except Exception:  # noqa: BLE001
            pass
        try:
            self.home_page.reload()
        except Exception:  # noqa: BLE001
            pass
        try:
            self.command_page.reload()
        except Exception:  # noqa: BLE001
            pass

    def change_password(self) -> None:
        from .login_dialog import open_change_password

        open_change_password(self.cfg, self)

    def reset_others_password(self) -> None:
        from .login_dialog import open_reset_password

        open_reset_password(self.cfg, self)

    def open_module(self, module_id: str) -> None:
        from .access import can_view_module, session_from_cfg

        user = (session_from_cfg(self.cfg).get("user") or "").strip() or None
        if module_id not in self.module_index:
            QMessageBox.information(self, "暂不可用", "该模块尚未上线。")
            return
        if module_id not in {"erp", "home"} and not can_view_module(user, module_id, self.cfg):
            QMessageBox.information(
                self,
                "无权限",
                "该模块仅对应部门可见。\n财务数据仅财务部、总经理岗、委外审计可看。",
            )
            return
        idx = self.module_index[module_id]
        self.stack.setCurrentIndex(idx)
        if hasattr(self, "back_erp_btn"):
            self.back_erp_btn.setVisible(module_id != "erp")
        page = self.stack.widget(idx)
        if hasattr(page, "reload"):
            try:
                page.reload()
            except Exception:  # noqa: BLE001
                pass
        if hasattr(page, "reload_recent"):
            try:
                page.reload_recent()
            except Exception:  # noqa: BLE001
                pass

    def refresh_omlx(self) -> None:
        from .omlx_ensure import ensure_local_llm
        self.status_lbl.setText("本地LLM：检测中…")
        self.status_lbl.setStyleSheet("color:#FEF3C7; font-weight:600; background:transparent;")
        self.status_lbl.repaint()
        ok, msg = ensure_local_llm(self.cfg, timeout_sec=45)
        if ok:
            self.status_lbl.setText(f"本地LLM：{msg}")
            self.status_lbl.setStyleSheet("color:#FFFFFF; font-weight:600; background:transparent;")
        else:
            self.status_lbl.setText(f"本地LLM：{msg}")
            self.status_lbl.setStyleSheet("color:#FDE68A; font-weight:600; background:transparent;")

    def fill_demo(self) -> None:
        self.input.setPlainText(
            """林凤娟工作汇报2026.7.23
1、仓库出入库核对
2、发货单复核
3、库存差异排查

裴向静工作汇报2026.7.23
1、绣花订单跟进
2、客户样品确认
3、交期协调

饶小川工作汇报2026.7.23
1、采购询价与下单
2、供应商到货跟催
3、物料异常处理
"""
        )

    def _reports_dir(self) -> Path:
        return Path(self.cfg.get("reports_dir") or "/Users/admin/ai-hq/泽众人效管理系统/工作汇报")

    def _export_structured_reports(self, text: str) -> dict[str, Any]:
        from .report_excel import export_reports_to_hub
        from .wechat_report_parse import parse_group_reports

        default_d = self.date_edit.date().toPyDate()
        reports = parse_group_reports(text, default_date=default_d)
        if not reports:
            return {"people": 0, "written": []}
        return export_reports_to_hub(reports, self._reports_dir(), also_raw=text)

    def ingest_clipboard(self) -> None:
        from PyQt6.QtWidgets import QApplication

        text = QApplication.clipboard().text().strip()
        if not text:
            QMessageBox.warning(self, "提示", "剪贴板是空的。先在微信群里把汇报复制出来。")
            return
        self.input.setPlainText(text)
        try:
            exported = self._export_structured_reports(text)
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "入库失败", str(e))
            return
        people = int(exported.get("people") or 0)
        if people <= 0:
            QMessageBox.information(
                self,
                "未识别到标准汇报",
                "已粘贴到左侧。若格式是「姓名工作汇报日期 + 1、2、3」，可再点一次；也可直接点「开始分析」。",
            )
            return
        QMessageBox.information(
            self,
            "剪贴板已入库",
            f"识别到 {people} 人汇报，已生成 Excel 到资料库「工作汇报」。\n可继续点「开始分析」算人效。",
        )
        self.msg_lbl.setText(f"剪贴板入库 · {people} 人")

    def harvest_wechat(self) -> None:
        try:
            from .wechat_harvest import harvest_wechat_report_files

            hub = Path(self.cfg.get("data_hub") or "/Users/admin/ai-hq/泽众人效管理系统")
            summary = harvest_wechat_report_files(
                self._reports_dir(),
                state_path=hub / "_系统" / "wechat_harvest_state.json",
            )
            n = len(summary.get("copied") or [])
            skip = len(summary.get("skipped_existing") or [])
            err = summary.get("errors") or []
            msg = f"新捞到 {n} 个汇报文件"
            if skip:
                msg += f"，已有 {skip} 个跳过"
            if err:
                first = err[0] if isinstance(err[0], str) else err[0]
                msg += f"\n注意：{first}"
            QMessageBox.information(self, "捞微信汇报", msg)
            self.msg_lbl.setText(f"微信附件 · 新捞 {n} · 跳过 {skip}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "捞取失败", str(e))

    def on_analyze(self) -> None:
        text = self.input.toPlainText().strip()
        if not text:
            QMessageBox.warning(self, "提示", "请先粘贴汇报文本")
            return
        try:
            exported = self._export_structured_reports(text)
            if exported.get("people"):
                self.msg_lbl.setText(f"已生成 {exported['people']} 人表格，开始分析…")
        except Exception:  # noqa: BLE001
            pass
        self.cfg.setdefault("bonus", {})["monthly_pool_cny"] = float(
            (self.cfg.get("bonus") or {}).get("monthly_pool_cny") or 20000
        )
        self.analyze_btn.setEnabled(False)
        if not self.msg_lbl.text():
            self.msg_lbl.setText("分析中…")
        elif "分析" not in self.msg_lbl.text():
            self.msg_lbl.setText(self.msg_lbl.text() + " · 分析中…")
        self.worker = AnalyzeWorker(self.cfg, text)
        self.worker.finished_ok.connect(self.on_analyzed)
        self.worker.failed.connect(self.on_failed)
        self.worker.start()

    def on_failed(self, err: str) -> None:
        self.analyze_btn.setEnabled(True)
        self.msg_lbl.setText(f"失败：{err}")
        QMessageBox.critical(self, "分析失败", err)

    def on_analyzed(self, rows: list, msg: str) -> None:
        self.analyze_btn.setEnabled(True)
        self.msg_lbl.setText(msg)
        if not rows:
            QMessageBox.information(self, "结果", "没有解析出任何人，请检查文本格式")
            return

        report_date = self.date_edit.date().toPyDate().isoformat()
        self.db.insert_reports(report_date, rows)

        history_scores: dict[str, list[float]] = {}
        for r in rows:
            hist = self.db.person_history(r["person_name"], limit=30)
            history_scores[r["person_name"]] = [float(h["score"]) for h in hist]

        scores = score_people(rows, self.cfg, history_scores)
        period = default_salary_period(self.date_edit.date().toPyDate())
        sal = self.cfg.get("salary") or {}
        if sal.get("use_fixed_base"):
            base = float(sal.get("fixed_base_cny") or 2000)
            from .monthly_batch import fixed_salary_map
            sal_map = fixed_salary_map([s["person_name"] for s in scores], base)
            cfg2 = {**self.cfg, "payroll": {**(self.cfg.get("payroll") or {}), "bonus_as_percent_of_base_cap": 99.0}}
            scores = merge_scores_with_salary(scores, sal_map, cfg2)
        else:
            sal_map = self.db.salary_map(period)
            scores = merge_scores_with_salary(scores, sal_map, self.cfg)
        self.db.upsert_scores(report_date, scores)
        self.last_scores = scores
        missing = [s["person_name"] for s in scores if not s.get("base_salary")]
        extra = f"；薪资期 {period}"
        if missing:
            extra += f"；未匹配薪资 {len(missing)} 人"
        self.msg_lbl.setText(msg + extra)
        self.render_table(scores)
        self.render_chart(scores)

    def render_table(self, scores: list[dict[str, Any]]) -> None:
        risk_map = {
            "normal": "正常",
            "warn": "预警",
            "suggest_exit": "建议辞退观察",
        }
        self.table.setRowCount(len(scores))
        for i, s in enumerate(scores):
            vals = [
                s["person_name"],
                f"{float(s.get('base_salary') or 0):.0f}",
                f"{s['hours']:.1f}",
                f"{s['output_count']:.0f}",
                f"{s['efficiency']:.2f}",
                f"{s['score']:.1f}",
                f"{s['bonus_suggest']:.0f}",
                f"{float(s.get('bonus_pct_of_base') or 0):.1f}%",
                f"{float(s.get('score_per_1k_cost') or 0):.1f}",
                risk_map.get(s["risk_level"], s["risk_level"]),
                s.get("advice") or "",
            ]
            for j, v in enumerate(vals):
                item = QTableWidgetItem(str(v))
                item.setToolTip(str(v))
                self.table.setItem(i, j, item)

    def render_chart(self, scores: list[dict[str, Any]]) -> None:
        self.figure.clear()
        self.figure.patch.set_facecolor("#FFFFFF")
        ax = self.figure.add_subplot(111)
        ax.set_facecolor("#FFFFFF")
        names = [s["person_name"] for s in scores]
        vals = [s["score"] for s in scores]
        colors = []
        for s in scores:
            if s["risk_level"] == "suggest_exit":
                colors.append("#DC2626")
            elif s["risk_level"] == "warn":
                colors.append("#D97706")
            else:
                colors.append("#2563EB")
        ax.barh(names[::-1], vals[::-1], color=colors[::-1])
        ax.set_xlabel("综合人效分")
        ax.set_xlim(0, 100)
        ax.set_title("人效排名（红=辞退观察 / 黄=预警 / 蓝=正常）")
        ax.tick_params(colors="#111827")
        for spine in ax.spines.values():
            spine.set_color("#D1D5DB")
        self.figure.tight_layout()
        self.canvas.draw()

    def open_wecom_sheet(self) -> None:
        import webbrowser
        url = ((self.cfg.get("salary") or {}).get("wecom_sheet_url") or "").strip()
        if not url:
            QMessageBox.warning(self, "提示", "config.json 未配置企微薪资表链接")
            return
        webbrowser.open(url)

    def import_salary(self) -> None:
        from PyQt6.QtWidgets import QFileDialog
        path, _ = QFileDialog.getOpenFileName(
            self,
            "选择财务导出的薪资表（Excel/CSV）",
            str(Path(self.cfg.get("_root", ".")) / "data" / "salary_imports"),
            "表格 (*.xlsx *.xls *.csv);;All (*.*)",
        )
        if not path:
            return
        try:
            rows = load_salary_file(path, self.cfg)
            period = default_salary_period(self.date_edit.date().toPyDate())
            # allow override via simple input? use period from filename YYYY-MM if present
            import re
            m = re.search(r"(20\d{2})[-_](\d{2})", Path(path).name)
            if m:
                period = f"{m.group(1)}-{m.group(2)}"
            n = self.db.upsert_salaries(period, rows, source_file=Path(path).name)
            QMessageBox.information(
                self,
                "导入成功",
                f"已导入 {n} 人薪资到账期 {period}。\n财务月底维护、次月7号你审核发薪——分析时会自动按账期匹配底薪。",
            )
            self.msg_lbl.setText(f"薪资已导入 · {period} · {n} 人")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "导入失败", str(e))

    def absorb_hub(self) -> None:
        try:
            from .absorb import absorb_hub as _absorb
            from .graspishop_bridge import absorb_graspishop_exports, api_status

            summary = _absorb(self.cfg)
            periods = summary.get("periods") or {}
            detail = ", ".join(f"{k}:{v}人" for k, v in sorted(periods.items()))
            harvest = summary.get("wechat_harvest") or {}
            copied = len(harvest.get("copied") or [])
            g_msg = ""
            try:
                snap = absorb_graspishop_exports(self.cfg)
                g_msg = (
                    f"\n管家婆：{api_status(self.cfg)}；"
                    f"导出文件 {len(snap.get('files') or [])}；"
                    f"库存行 {snap.get('counts', {}).get('inventory', 0)}"
                )
            except Exception as ge:  # noqa: BLE001
                g_msg = f"\n管家婆吸收跳过：{ge}"
            QMessageBox.information(
                self,
                "吸收完成",
                f"资料库：{summary.get('hub')}\n"
                f"已入库账期：{detail or '无'}\n"
                f"工作汇报文件：{len(summary.get('report_files') or [])} 个\n"
                f"微信附件新捞：{copied} 个"
                f"{g_msg}",
            )
            self.msg_lbl.setText(f"资料库已吸收 · {detail} · 微信+{copied}")
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "吸收失败", str(e))

    def run_monthly(self) -> None:
        try:
            from .monthly_batch import run_monthly
            d = self.date_edit.date().toPyDate()
            summary = run_monthly(self.cfg, year=d.year, month=d.month)
            ranking = summary.get("ranking") or []
            # show in table
            scores = []
            for r in ranking:
                scores.append({
                    "person_name": r["name"],
                    "base_salary": summary.get("fixed_base") or 2000,
                    "hours": 0,
                    "output_count": r.get("items") or 0,
                    "efficiency": 0,
                    "score": r.get("score") or 0,
                    "bonus_suggest": r.get("bonus") or 0,
                    "bonus_pct_of_base": round(100.0 * float(r.get("bonus") or 0) / max(float(summary.get("fixed_base") or 2000), 1), 1),
                    "score_per_1k_cost": 0,
                    "risk_level": r.get("risk") or "normal",
                    "advice": r.get("advice") or "",
                })
            self.last_scores = scores
            self.render_table(scores)
            self.render_chart(scores)
            desk = summary.get("desktop_copy") or summary.get("xlsx")
            QMessageBox.information(
                self,
                "月度结算完成",
                f"账期 {summary.get('period')} · {summary.get('people')} 人\n"
                f"底薪统一 {summary.get('fixed_base')} 元\n"
                f"已分配奖金合计 {summary.get('total_bonus_allocated')} 元\n"
                f"结果表：{desk}",
            )
            self.msg_lbl.setText(f"月度结算 · {summary.get('period')} · {summary.get('people')}人")
            try:
                self.dashboard.reload()
                self.open_module("payroll")
                self.tabs.setCurrentIndex(0)
                self.command_page.reload()
            except Exception:  # noqa: BLE001
                pass
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "月度结算失败", str(e))

    def run_orchestrate(self) -> None:
        try:
            from .company_orchestrate import run_company_orchestrate
            d = self.date_edit.date().toPyDate()
            self.msg_lbl.setText("全盘统筹迭代中（约200轮）…")
            summary = run_company_orchestrate(self.cfg, iterations=200, year=d.year, month=d.month)
            desk = summary.get("desktop_copy") or summary.get("xlsx")
            QMessageBox.information(
                self,
                "全盘统筹完成",
                f"账期 {summary.get('period')}\n"
                f"花名册 {summary.get('roster_people')} 人 · 已汇报 {summary.get('reported_people')} · 未汇报 {summary.get('unreported_people')}\n"
                f"建议发薪总额 {summary.get('total_suggested_payroll')} 元\n"
                f"结果表：{desk}",
            )
            self.msg_lbl.setText(f"全盘统筹完成 · {summary.get('period')}")
            try:
                self.dashboard.reload()
                self.open_module("payroll")
                self.tabs.setCurrentIndex(0)
                self.command_page.reload()
            except Exception:  # noqa: BLE001
                pass
        except Exception as e:  # noqa: BLE001
            QMessageBox.critical(self, "全盘统筹失败", str(e))
