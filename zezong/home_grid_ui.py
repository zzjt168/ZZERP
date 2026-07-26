"""Mac 端九宫格首页 —— 与手机端同一模块目录 / 同一视觉语言。"""
from __future__ import annotations

from typing import Any, Callable

from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont
from PyQt6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .brand import BLUE, BLUE2, BRAND_NAME, BRAND_TAGLINE
from .mobile_modules import dept_sections_for_user


class _Tile(QFrame):
    def __init__(
        self,
        tile: dict[str, Any],
        on_click: Callable[[str], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("zzTile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumSize(132, 118)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        live = tile.get("status") == "live"
        self._id = str(tile.get("id") or "")
        self._live = live
        self._on_click = on_click

        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 14, 10, 12)
        em = QLabel(str(tile.get("emoji") or "▫️"))
        em.setAlignment(Qt.AlignmentFlag.AlignCenter)
        em.setFont(QFont("PingFang SC", 22))
        title = QLabel(str(tile.get("title") or ""))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setFont(QFont("PingFang SC", 12, QFont.Weight.Bold))
        title.setStyleSheet("color:#111827;")
        blurb = QLabel(str(tile.get("blurb") or ""))
        blurb.setAlignment(Qt.AlignmentFlag.AlignCenter)
        blurb.setWordWrap(True)
        blurb.setStyleSheet("color:#374151; font-size:12px;")
        lay.addWidget(em)
        lay.addWidget(title)
        lay.addWidget(blurb)
        if not live:
            soon = QLabel("即将上线")
            soon.setAlignment(Qt.AlignmentFlag.AlignCenter)
            soon.setStyleSheet("color:#B91C1C; font-size:12px; font-weight:600;")
            lay.addWidget(soon)
            self.setStyleSheet(
                "QFrame#zzTile { background:#FFF; border:1px solid #E5E7EB; border-radius:14px; }"
            )
        else:
            self.setStyleSheet(
                f"QFrame#zzTile {{ background:#FFF; border:1px solid #E5E7EB; border-radius:14px; }}"
                f"QFrame#zzTile:hover {{ border:1px solid {BLUE2}; background:#EFF6FF; }}"
            )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            if not self._live:
                from PyQt6.QtWidgets import QMessageBox

                QMessageBox.information(
                    self,
                    BRAND_NAME,
                    "该模块即将上线。\n手机与电脑会同步推进；先用「工作汇报」「合同盖章」。",
                )
            else:
                self._on_click(self._id)
        super().mousePressEvent(event)


class HomeGridPage(QWidget):
    """与手机九宫格同构：按部门分块、按权限过滤。"""

    def __init__(
        self,
        cfg: dict[str, Any],
        *,
        on_open_module: Callable[[str], None],
        parent=None,
    ) -> None:
        super().__init__(parent)
        self.cfg = cfg
        self._on_open = on_open_module

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 16)

        banner = QFrame()
        banner.setObjectName("zzBanner")
        bl = QVBoxLayout(banner)
        t = QLabel(f"{BRAND_NAME} · {BRAND_TAGLINE}")
        t.setFont(QFont("PingFang SC", 13, QFont.Weight.Bold))
        t.setStyleSheet(f"color:{BLUE};")
        s = QLabel(
            "电脑与手机是同一套权限与模块目录。"
            "点格子进入模块；灰色「即将上线」表示后续从 Mac 功能迁入手机。"
        )
        s.setWordWrap(True)
        s.setStyleSheet("color:#1E3A8A; font-size:13px;")
        bl.addWidget(t)
        bl.addWidget(s)
        root.addWidget(banner)

        self.who = QLabel("")
        self.who.setStyleSheet("color:#1F2937; font-size:13px; font-weight:600; margin:8px 0;")
        root.addWidget(self.who)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.inner = QWidget()
        self.inner_l = QVBoxLayout(self.inner)
        self.inner_l.setSpacing(8)
        scroll.setWidget(self.inner)
        root.addWidget(scroll, stretch=1)

        self.reload()

    def reload(self) -> None:
        from .access import session_from_cfg

        # clear
        while self.inner_l.count():
            item = self.inner_l.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        sess = session_from_cfg(self.cfg)
        user = (sess.get("user") or "").strip()
        dept = sess.get("dept_label") or "—"
        self.who.setText(f"当前账号：{user or '未登录'} · {dept}")

        if not user:
            self.inner_l.addWidget(QLabel("请先登录"))
            self.inner_l.addStretch(1)
            return

        sections = dept_sections_for_user(user, self.cfg)
        for sec in sections:
            h = QLabel(str(sec.get("dept") or ""))
            h.setFont(QFont("PingFang SC", 12, QFont.Weight.DemiBold))
            h.setStyleSheet("color:#111827; margin-top:10px;")
            self.inner_l.addWidget(h)

            grid_wrap = QWidget()
            grid = QGridLayout(grid_wrap)
            grid.setContentsMargins(0, 0, 0, 0)
            grid.setHorizontalSpacing(12)
            grid.setVerticalSpacing(12)
            tiles = sec.get("tiles") or []
            cols = 4
            for i, t in enumerate(tiles):
                tile = _Tile(t, self._open)
                grid.addWidget(tile, i // cols, i % cols)
            # stretch empty columns
            for c in range(cols):
                grid.setColumnStretch(c, 1)
            self.inner_l.addWidget(grid_wrap)

        tip = QLabel("提示：手机端打开同一服务，界面与权限和这里一致。")
        tip.setStyleSheet("color:#1F2937; font-size:12px; margin-top:12px;")
        self.inner_l.addWidget(tip)
        self.inner_l.addStretch(1)

    def _open(self, module_id: str) -> None:
        # 手机「发起审批」在 Mac 进待办页（可快捷发起）
        if module_id == "approve":
            module_id = "todo"
        self._on_open(module_id)
