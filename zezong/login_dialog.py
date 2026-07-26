"""登录 / 切换部门账号。

当前阶段：默认不设密码，选账号即可进入；成熟后再开 access.require_password。
"""
from __future__ import annotations

from typing import Any

from PyQt6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QVBoxLayout,
    QWidget,
)

from .access import can_view_finance, dept_display, is_audit_admin, is_exec, known_users, roles_of, set_session, visible_modules
from .auth_passwords import passwords_enabled, reset_password_to_default, set_password, verify_password
from .config import save_config


class LoginDialog(QDialog):
    def __init__(self, cfg: dict[str, Any], parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self._need_pwd = passwords_enabled(cfg)
        self.setWindowTitle("泽众智管 · 选择账号" if not self._need_pwd else "泽众智管 · 登录")
        self.setMinimumWidth(440)

        root = QVBoxLayout(self)
        if self._need_pwd:
            root.addWidget(
                QLabel(
                    "请选择自己的账号并输入密码。\n"
                    "禁止冒用他人账号；财务与审计数据受密码保护。"
                )
            )
        else:
            root.addWidget(
                QLabel(
                    "请选择自己的账号进入（当前试用期暂不设密码，成熟后再加）。\n"
                    "仍按部门权限看模块；财务数据仅财务部 / 总经理岗 / 委外审计可见。"
                )
            )
        root.addWidget(QLabel("我是谁"))
        self.combo = QComboBox()
        users = known_users()
        last = ((cfg.get("access") or {}).get("last_user") or "").strip()
        self.combo.addItems(users)
        if last in users:
            self.combo.setCurrentText(last)
        self.combo.currentTextChanged.connect(self._preview)
        root.addWidget(self.combo)

        self.preview = QLabel("")
        self.preview.setWordWrap(True)
        self.preview.setStyleSheet("color:#1F2937; background:#F8FAFC; padding:8px;")
        root.addWidget(self.preview)

        self.pwd = QLineEdit()
        self.pwd.setEchoMode(QLineEdit.EchoMode.Password)
        self.pwd.setPlaceholderText("请输入密码")
        self.pwd.returnPressed.connect(self._try_accept)
        if self._need_pwd:
            root.addWidget(QLabel("密码"))
            root.addWidget(self.pwd)
        else:
            self.pwd.hide()

        self.err = QLabel("")
        self.err.setStyleSheet("color:#B91C1C;")
        root.addWidget(self.err)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Ok).setText("进入" if not self._need_pwd else "登录")
        buttons.accepted.connect(self._try_accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)
        self._preview(self.combo.currentText())
        if self._need_pwd:
            self.pwd.setFocus()
        else:
            self.combo.setFocus()

    def _preview(self, name: str) -> None:
        depts = dept_display(name) or "—"
        if self._need_pwd:
            self.preview.setText(f"部门：{depts}\n请输入该账号密码后登录。")
            self.pwd.clear()
        else:
            roles = "、".join(roles_of(name)) or "—"
            fin = "可看财务" if can_view_finance(name, self.cfg) else "无财务权限"
            mods = "、".join(sorted(visible_modules(name, self.cfg)))
            self.preview.setText(f"部门：{depts}\n岗位：{roles}\n权限：{fin}\n可见模块：{mods}")
        self.err.setText("")

    def selected_user(self) -> str:
        return self.combo.currentText().strip()

    def _try_accept(self) -> None:
        user = self.selected_user()
        if not user:
            self.err.setText("请选择账号")
            return
        if self._need_pwd and not verify_password(user, self.pwd.text(), self.cfg):
            self.err.setText("密码不对，请重试（或找总经理 / 委外审计重置）")
            self.pwd.selectAll()
            self.pwd.setFocus()
            return
        self.accept()


class ChangePasswordDialog(QDialog):
    def __init__(self, cfg: dict[str, Any], user: str, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.user = user
        self.setWindowTitle(f"修改密码 · {user}")
        self.setMinimumWidth(400)
        root = QVBoxLayout(self)
        form = QFormLayout()
        self.old = QLineEdit()
        self.old.setEchoMode(QLineEdit.EchoMode.Password)
        self.new1 = QLineEdit()
        self.new1.setEchoMode(QLineEdit.EchoMode.Password)
        self.new2 = QLineEdit()
        self.new2.setEchoMode(QLineEdit.EchoMode.Password)
        form.addRow("当前密码", self.old)
        form.addRow("新密码（至少6位）", self.new1)
        form.addRow("再输一次", self.new2)
        root.addLayout(form)
        self.err = QLabel("")
        self.err.setStyleSheet("color:#B91C1C;")
        root.addWidget(self.err)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._save)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _save(self) -> None:
        if not verify_password(self.user, self.old.text(), self.cfg):
            self.err.setText("当前密码不对")
            return
        if self.new1.text() != self.new2.text():
            self.err.setText("两次新密码不一致")
            return
        try:
            set_password(self.user, self.new1.text(), self.cfg)
        except ValueError as e:
            self.err.setText(str(e))
            return
        QMessageBox.information(self, "已改好", "密码已更新，下次登录请用新密码。")
        self.accept()


class ResetPasswordDialog(QDialog):
    """总经理 / 委外审计：把某人重置回初始规则口令。"""

    def __init__(self, cfg: dict[str, Any], admin: str, parent=None) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self.admin = admin
        self.setWindowTitle("重置他人密码")
        root = QVBoxLayout(self)
        root.addWidget(QLabel(f"操作人：{admin}\n将所选账号重置为系统初始口令，并当面告知对方。"))
        self.combo = QComboBox()
        self.combo.addItems(known_users())
        root.addWidget(self.combo)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._do)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _do(self) -> None:
        target = self.combo.currentText().strip()
        plain = reset_password_to_default(target, self.cfg)
        QMessageBox.information(
            self,
            "已重置",
            f"{target} 的新初始密码是：\n\n{plain}\n\n请当面告知本人，勿发群。",
        )
        self.accept()


def ensure_login(cfg: dict[str, Any], parent=None) -> bool:
    """弹出选账号；若开启 require_password 则校验密码。"""
    access = cfg.get("access") or {}
    if access.get("auto_login") and access.get("last_user") in known_users():
        # 无密码阶段：auto_login 可直接进；有密码阶段仍须弹窗（除非显式跳过）
        if (not passwords_enabled(cfg)) or (not access.get("require_password_on_auto", True)):
            set_session(cfg, access["last_user"])
            return True

    dlg = LoginDialog(cfg, parent)
    if dlg.exec() != QDialog.DialogCode.Accepted:
        return False
    user = dlg.selected_user()
    if not user:
        return False
    set_session(cfg, user)
    try:
        save_config(cfg)
    except Exception:  # noqa: BLE001
        pass
    return True


def open_change_password(cfg: dict[str, Any], parent: QWidget | None = None) -> None:
    from .access import session_from_cfg

    if not passwords_enabled(cfg):
        QMessageBox.information(parent, "暂未启用", "当前试用期不设密码，成熟后再开。")
        return
    user = (session_from_cfg(cfg).get("user") or "").strip()
    if not user:
        QMessageBox.warning(parent, "未登录", "请先登录")
        return
    ChangePasswordDialog(cfg, user, parent).exec()


def open_reset_password(cfg: dict[str, Any], parent: QWidget | None = None) -> None:
    from .access import session_from_cfg

    if not passwords_enabled(cfg):
        QMessageBox.information(parent, "暂未启用", "当前试用期不设密码，成熟后再开。")
        return
    admin = (session_from_cfg(cfg).get("user") or "").strip()
    if not (is_exec(admin) or is_audit_admin(admin)):
        QMessageBox.warning(parent, "无权限", "仅总经理岗或委外审计可重置他人密码。")
        return
    ResetPasswordDialog(cfg, admin, parent).exec()
