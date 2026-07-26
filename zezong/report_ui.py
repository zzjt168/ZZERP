"""Mac 端「工作汇报」—— 与手机端同一入库路径，供人效评估。"""
from __future__ import annotations

import datetime as _dt
from pathlib import Path
from typing import Any

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QDateEdit,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .brand import BLUE, MUTED, OK, RED_TEXT


class ReportPage(QWidget):
    def __init__(self, cfg: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        root = QVBoxLayout(self)
        tip = QLabel(
            "每天在这里或手机里录几条工作内容，写入资料库「工作汇报」。\n"
            "与微信粘贴分析是同一套文件，系统评人效更方便。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{MUTED};")
        root.addWidget(tip)

        row = QHBoxLayout()
        row.addWidget(QLabel("汇报日期"))
        self.date = QDateEdit()
        self.date.setCalendarPopup(True)
        self.date.setDate(_dt.date.today())
        row.addWidget(self.date)
        row.addStretch(1)
        root.addLayout(row)

        root.addWidget(QLabel("今日工作（每行一条）"))
        self.items = QTextEdit()
        self.items.setPlaceholderText("跟进客户报价\n核对发货\n…")
        self.items.setMinimumHeight(160)
        root.addWidget(self.items)

        root.addWidget(QLabel("补充说明（可选）"))
        self.extra = QLineEdit()
        root.addWidget(self.extra)

        btn = QPushButton("提交汇报")
        btn.setObjectName("zzPrimary")
        btn.clicked.connect(self.submit)
        root.addWidget(btn)

        self.status = QLabel("")
        root.addWidget(self.status)

        root.addWidget(QLabel("我最近提交"))
        self.recent = QLabel("—")
        self.recent.setWordWrap(True)
        self.recent.setStyleSheet(f"color:{MUTED};")
        root.addWidget(self.recent)
        root.addStretch(1)
        self.reload_recent()

    def _reports_dir(self) -> Path:
        return Path(self.cfg.get("reports_dir") or "/Users/admin/ai-hq/泽众人效管理系统/工作汇报")

    def reload_recent(self) -> None:
        from .access import session_from_cfg
        import re

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        root = self._reports_dir()
        if not user or not root.exists():
            self.recent.setText("还没有提交记录")
            return
        pat = re.compile(re.escape(user) + r"工作汇报")
        paths = [p for p in root.glob("*.xlsx") if pat.search(p.name)]
        paths.sort(key=lambda x: x.stat().st_mtime, reverse=True)
        if not paths:
            self.recent.setText("还没有提交记录")
            return
        lines = []
        for fp in paths[:8]:
            m = _dt.datetime.fromtimestamp(fp.stat().st_mtime).strftime("%Y-%m-%d %H:%M")
            lines.append(f"· {fp.name}  （{m}）")
        self.recent.setText("\n".join(lines))

    def submit(self) -> None:
        from .access import dept_display, roles_of, session_from_cfg
        from .report_excel import write_person_report_xlsx, _find_template
        from .wechat_report_parse import PersonReport

        user = (session_from_cfg(self.cfg).get("user") or "").strip()
        if not user:
            QMessageBox.warning(self, "未登录", "请先登录")
            return
        items = [ln.strip() for ln in self.items.toPlainText().splitlines() if ln.strip()]
        extra = self.extra.text().strip()
        if extra:
            items.append(extra)
        if not items:
            self.status.setStyleSheet(f"color:{RED_TEXT};")
            self.status.setText("请至少写一条工作内容")
            return
        qd = self.date.date()
        d = _dt.date(qd.year(), qd.month(), qd.day())
        date_s = d.isoformat()
        report = PersonReport(person_name=user, report_date=date_s, items=items, raw="\n".join(items))
        root = self._reports_dir()
        root.mkdir(parents=True, exist_ok=True)
        fname = f"{user}工作汇报{d.year}.{d.month}.{d.day}.xlsx"
        out_path = root / fname
        template = _find_template(root)
        write_person_report_xlsx(
            report,
            out_path,
            template_path=template,
            dept=dept_display(user) or "",
            title="、".join(roles_of(user)[:2]),
        )
        day_dir = root / "群日报" / date_s
        day_dir.mkdir(parents=True, exist_ok=True)
        write_person_report_xlsx(
            report,
            day_dir / fname,
            template_path=template,
            dept=dept_display(user) or "",
            title="、".join(roles_of(user)[:2]),
        )
        self.status.setStyleSheet(f"color:{OK};")
        self.status.setText(f"已提交：{fname}")
        self.reload_recent()
