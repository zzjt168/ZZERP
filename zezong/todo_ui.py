"""Mac 端「我的待办」—— 与手机 OA 同一库。"""
from __future__ import annotations

from typing import Any

from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .brand import BLUE, MUTED, OK, RED_TEXT
from .oa_rules import can_approve_kind
from .oa_store import OaStore


class TodoPage(QWidget):
    def __init__(self, cfg: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        root = QVBoxLayout(self)
        tip = QLabel(
            "与手机「待办」同一套数据：请假 / 报销 / 用章。\n"
            "有审批权的人可在此通过或驳回；申请人可看自己单据进度。"
        )
        tip.setWordWrap(True)
        tip.setStyleSheet(f"color:{MUTED};")
        root.addWidget(tip)

        # 快捷发起（与手机一致）
        create_row = QHBoxLayout()
        self.kind = QLabel("快捷发起：")
        create_row.addWidget(self.kind)
        for kind, label in (("leave", "请假"), ("expense", "报销"), ("seal_use", "用章")):
            b = QPushButton(label)
            b.clicked.connect(lambda _=False, k=kind: self._quick_create(k))
            create_row.addWidget(b)
        create_row.addStretch(1)
        root.addLayout(create_row)

        self.summary = QLabel("")
        self.summary.setStyleSheet(f"color:{BLUE}; font-weight:600;")
        root.addWidget(self.summary)

        row = QHBoxLayout()
        self.btn_refresh = QPushButton("刷新")
        self.btn_refresh.clicked.connect(self.reload)
        self.btn_ok = QPushButton("通过选中")
        self.btn_ok.setObjectName("zzPrimary")
        self.btn_ok.clicked.connect(lambda: self._decide(True))
        self.btn_no = QPushButton("驳回选中")
        self.btn_no.setObjectName("zzDanger")
        self.btn_no.clicked.connect(lambda: self._decide(False))
        row.addWidget(self.btn_refresh)
        row.addWidget(self.btn_ok)
        row.addWidget(self.btn_no)
        row.addStretch(1)
        root.addLayout(row)

        root.addWidget(QLabel("审批意见（可选）"))
        self.note = QTextEdit()
        self.note.setMaximumHeight(60)
        root.addWidget(self.note)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(["单号", "类型", "标题", "申请人", "状态", "时间"])
        self.table.setSelectionBehavior(QTableWidget.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        root.addWidget(self.table, stretch=1)

        self._rows: list[dict[str, Any]] = []
        self.reload()

    def _quick_create(self, kind: str) -> None:
        from PyQt6.QtWidgets import QInputDialog

        from .oa_rules import approver_candidates
        from .oa_store import OaStore

        user = self._user()
        if not user:
            QMessageBox.warning(self, "未登录", "请先登录")
            return
        store = OaStore(self.cfg)
        payload: dict[str, Any] = {}
        title = ""
        if kind == "leave":
            reason, ok = QInputDialog.getText(self, "请假", "事由：")
            if not ok or not reason.strip():
                return
            from datetime import date

            d = date.today().isoformat()
            payload = {"start": d, "end": d, "reason": reason.strip()}
            title = f"请假 {d} ~ {d}"
        elif kind == "expense":
            amt_s, ok = QInputDialog.getText(self, "报销", "金额（元）：")
            if not ok:
                return
            try:
                amount = float(amt_s)
            except ValueError:
                QMessageBox.warning(self, "格式", "金额不对")
                return
            reason, ok = QInputDialog.getText(self, "报销", "说明：")
            if not ok or not reason.strip():
                return
            payload = {"category": "其它", "amount": amount, "reason": reason.strip()}
            title = f"其它 ¥{amount:g}"
        else:
            company, ok = QInputDialog.getText(self, "用章", "公司/印章：")
            if not ok or not company.strip():
                return
            reason, ok = QInputDialog.getText(self, "用章", "事由：")
            if not ok or not reason.strip():
                return
            payload = {"company": company.strip(), "file": "", "reason": reason.strip()}
            title = f"用章 · {company.strip()}"
        store.create_approval(
            kind=kind,
            applicant=user,
            title=title,
            payload=payload,
            notify_users=approver_candidates(kind),
        )
        QMessageBox.information(self, "已提交", "审批已提交，相关负责人会在待办里看到。")
        self.reload()

    def _user(self) -> str:
        from .access import session_from_cfg

        return (session_from_cfg(self.cfg).get("user") or "").strip()

    def reload(self) -> None:
        user = self._user()
        store = OaStore(self.cfg)
        pending = [
            a
            for a in store.list_approvals_for_user(user, scope="todo")
            if can_approve_kind(user, a["kind"]) and a["applicant"] != user
        ]
        mine = store.list_approvals_for_user(user, scope="mine")
        # 展示：待我批在前，再附我发起的（去重）
        seen = set()
        rows: list[dict[str, Any]] = []
        for a in pending + mine:
            if a["id"] in seen:
                continue
            seen.add(a["id"])
            rows.append(a)
        self._rows = rows
        summ = store.todo_summary(user, len(pending))
        self.summary.setText(
            f"待我批 {summ['pending_approve']} · 未读消息 {summ['unread_notifications']} · 列表 {len(rows)} 条"
        )
        self.table.setRowCount(0)
        for a in rows:
            r = self.table.rowCount()
            self.table.insertRow(r)
            vals = [
                str(a["id"]),
                a.get("kind_label") or a["kind"],
                a.get("title") or "",
                a.get("applicant") or "",
                a.get("status") or "",
                a.get("created_at") or "",
            ]
            for c, v in enumerate(vals):
                self.table.setItem(r, c, QTableWidgetItem(v))
        self.table.resizeColumnsToContents()

    def _decide(self, approve: bool) -> None:
        user = self._user()
        rows = self.table.selectionModel().selectedRows()
        if not rows:
            QMessageBox.information(self, "提示", "请先选中一行")
            return
        idx = rows[0].row()
        if idx < 0 or idx >= len(self._rows):
            return
        a = self._rows[idx]
        if a["status"] != "pending":
            QMessageBox.information(self, "提示", "该单已处理")
            return
        if not can_approve_kind(user, a["kind"]):
            QMessageBox.warning(self, "无权限", "你没有这单的审批权")
            return
        if a["applicant"] == user:
            QMessageBox.warning(self, "不可", "不能审批自己的单据")
            return
        store = OaStore(self.cfg)
        try:
            store.decide(
                int(a["id"]),
                decided_by=user,
                approve=approve,
                note=self.note.toPlainText().strip(),
            )
        except ValueError as e:
            QMessageBox.warning(self, "失败", str(e))
            return
        self.note.clear()
        self.reload()
        QMessageBox.information(self, "搞定了", "已" + ("通过" if approve else "驳回"))
