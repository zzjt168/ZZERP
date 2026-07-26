"""表格 / 标签截断时：鼠标悬停显示全文。

系统原生 QToolTip 在屏幕边缘、长文、换行时经常裁切。
本模块用自定义悬浮窗 + 应用级事件过滤，保证全文落在可见区域内。
"""
from __future__ import annotations

from html import escape
from typing import Any

from PyQt6.QtCore import QEvent, QObject, QPoint, QTimer, Qt
from PyQt6.QtGui import QCursor, QGuiApplication
from PyQt6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .brand import FONT_CN, INK, TIP_BG, TIP_LINE


_SMART: "_SmartTipHost | None" = None
_FILTER: "_TipEventFilter | None" = None


def _fmt_tip_html(text: str) -> str:
    t = (text or "").strip()
    if not t:
        return ""
    return escape(t).replace("\n", "<br/>")


class _SmartTipHost(QFrame):
    """全局唯一的智能悬停窗：自动换行、贴边翻转、过长可滚。"""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.ToolTip
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
        self.setObjectName("zzSmartTip")
        self.setStyleSheet(
            f"""
            QFrame#zzSmartTip {{
                background: {TIP_BG};
                border: 1px solid {TIP_LINE};
                border-radius: 6px;
            }}
            QLabel#zzSmartTipBody {{
                color: {INK};
                background: transparent;
                font-size: 13px;
                font-family: {FONT_CN};
                padding: 2px;
            }}
            QScrollArea {{
                background: transparent;
                border: none;
            }}
            """
        )
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 8, 10, 8)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self._scroll.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self._body = QLabel()
        self._body.setObjectName("zzSmartTipBody")
        self._body.setWordWrap(True)
        self._body.setTextFormat(Qt.TextFormat.RichText)
        self._body.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        self._scroll.setWidget(self._body)
        lay.addWidget(self._scroll)
        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.timeout.connect(self.hide)

    def show_text(self, text: str, global_pos: QPoint) -> None:
        html = _fmt_tip_html(text)
        if not html:
            self.hide()
            return

        screen = QGuiApplication.screenAt(global_pos) or QGuiApplication.primaryScreen()
        if screen is None:
            self.hide()
            return
        avail = screen.availableGeometry()
        # 宽度：屏幕 45%，上限 720、下限 320 —— 先定宽再算高，避免换行高度裁切
        max_w = max(320, min(720, int(avail.width() * 0.45)))
        max_h = max(160, int(avail.height() * 0.75))
        inner_w = max_w - 28

        self._body.setMinimumWidth(inner_w)
        self._body.setMaximumWidth(inner_w)
        self._body.setFixedWidth(inner_w)
        self._body.setText(html)
        body_h = max(self._body.heightForWidth(inner_w), self._body.sizeHint().height())
        self._body.resize(inner_w, body_h)

        need_w = max_w
        need_h = body_h + 28
        use_h = min(need_h, max_h)
        self._scroll.setFixedHeight(max(80, use_h - 20))
        self.resize(need_w, use_h)

        # 默认在光标右下；贴边则翻到左侧 / 上方
        x = global_pos.x() + 14
        y = global_pos.y() + 18
        if x + self.width() > avail.right() - 6:
            x = global_pos.x() - self.width() - 12
        if x < avail.left() + 6:
            x = avail.left() + 6
        if y + self.height() > avail.bottom() - 6:
            y = global_pos.y() - self.height() - 14
        if y < avail.top() + 6:
            y = avail.top() + 6
        if y + self.height() > avail.bottom() - 6:
            y = max(avail.top() + 6, avail.bottom() - self.height() - 6)

        self.move(x, y)
        self.show()
        self.raise_()
        self._hide_timer.stop()

    def schedule_hide(self, ms: int = 120) -> None:
        self._hide_timer.start(ms)

    def cancel_hide(self) -> None:
        self._hide_timer.stop()


def smart_tip() -> _SmartTipHost:
    global _SMART
    if _SMART is None:
        _SMART = _SmartTipHost()
    return _SMART


def _tip_text_for(obj: QObject, local_pos: QPoint) -> str:
    """从控件 / 表格单元格取出应显示的全文。"""
    # 表格：优先单元格 tip，否则单元格全文
    if isinstance(obj, QTableWidget):
        idx = obj.indexAt(local_pos)
        if idx.isValid():
            tip = idx.data(Qt.ItemDataRole.ToolTipRole)
            if tip:
                return str(tip).strip()
            disp = idx.data(Qt.ItemDataRole.DisplayRole)
            if disp is not None and str(disp).strip():
                return str(disp).strip()
        # 表头
        header = obj.horizontalHeader()
        if header is not None and header.geometry().contains(local_pos):
            col = header.logicalIndexAt(local_pos)
            if col >= 0:
                h = obj.horizontalHeaderItem(col)
                if h is not None:
                    return (h.toolTip() or h.text() or "").strip()
        return ""

    # 普通控件
    if isinstance(obj, QWidget):
        tip = (obj.toolTip() or "").strip()
        if tip:
            return tip
        if isinstance(obj, QLabel):
            t = (obj.text() or "").strip()
            # 去掉过短、纯装饰
            if t and len(t) > 8 and not t.startswith("Q"):
                return t
    return ""


class _TipEventFilter(QObject):
    """拦截全局 ToolTip / Leave，改走智能悬停窗。"""

    def eventFilter(self, obj: QObject, event: QEvent) -> bool:  # noqa: N802
        et = event.type()
        if et == QEvent.Type.ToolTip:
            from PyQt6.QtGui import QHelpEvent

            if not isinstance(event, QHelpEvent):
                return False
            if not isinstance(obj, QWidget):
                return False

            target: QObject = obj
            local = event.pos()
            parent = obj.parent()
            # 表格 tip 多半打在 viewport 上；indexAt 要用 viewport 坐标
            if isinstance(parent, QTableWidget) and obj is parent.viewport():
                target = parent
                local = event.pos()
            elif isinstance(obj, QTableWidget):
                target = obj
                vp = obj.viewport()
                if vp is not None:
                    local = vp.mapFrom(obj, event.pos())

            text = _tip_text_for(target, local)
            if not text and isinstance(obj, QWidget):
                text = (obj.toolTip() or "").strip()
            if text:
                smart_tip().cancel_hide()
                smart_tip().show_text(text, event.globalPos())
                return True  # 吃掉原生 tip，避免双层/裁切
            smart_tip().hide()
            return False

        if et in {
            QEvent.Type.Leave,
            QEvent.Type.HoverLeave,
            QEvent.Type.WindowDeactivate,
            QEvent.Type.MouseButtonPress,
            QEvent.Type.Wheel,
            QEvent.Type.KeyPress,
        }:
            tip = smart_tip()
            if tip.isVisible():
                tip.schedule_hide(80)
        return False


def install_smart_tooltips(app: QApplication | None = None) -> None:
    """应用启动时装一次，覆盖全窗口悬停。"""
    global _FILTER
    app = app or QApplication.instance()
    if app is None:
        return
    if _FILTER is not None:
        return
    _FILTER = _TipEventFilter(app)
    app.installEventFilter(_FILTER)
    # 预创建宿主，避免首次悬停卡顿
    smart_tip()


def tip_item(
    text: Any,
    *,
    tip: str | None = None,
    align_right: bool = False,
) -> QTableWidgetItem:
    """带悬停全文的单元格。"""
    s = "" if text is None else str(text)
    item = QTableWidgetItem(s)
    item.setToolTip(tip if tip is not None else s)
    if align_right:
        item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
    return item


def _header_tips(table: QTableWidget, labels: list[str] | None = None) -> None:
    if labels is not None:
        for c, lab in enumerate(labels):
            h = table.horizontalHeaderItem(c)
            if h is not None:
                h.setToolTip(str(lab))
            elif c < table.columnCount():
                item = QTableWidgetItem(str(lab))
                item.setToolTip(str(lab))
                table.setHorizontalHeaderItem(c, item)
        return
    for c in range(table.columnCount()):
        h = table.horizontalHeaderItem(c)
        if h is not None and h.text() and not h.toolTip():
            h.setToolTip(h.text())


def refresh_table_tooltips(table: QTableWidget) -> None:
    """给已有单元格 / 表头补上 tooltip（全文）。"""
    _header_tips(table)
    for r in range(table.rowCount()):
        for c in range(table.columnCount()):
            it = table.item(r, c)
            if it is None:
                continue
            # 始终与正文同步，避免旧 tip 残留
            it.setToolTip(it.text())


def attach_table_tooltips(table: QTableWidget) -> None:
    """配置表格：截断显示 + setItem / 表头自动带 tip。可重复调用。"""
    if getattr(table, "_zezong_tip_attached", False):
        refresh_table_tooltips(table)
        return

    table.setTextElideMode(Qt.TextElideMode.ElideRight)
    table.setWordWrap(False)
    table.setMouseTracking(True)
    if table.viewport() is not None:
        table.viewport().setMouseTracking(True)

    orig_set_item = table.setItem

    def set_item_with_tip(row: int, col: int, item: QTableWidgetItem | None) -> None:
        if item is not None:
            if not item.toolTip():
                item.setToolTip(item.text())
            elif item.text() and item.toolTip() != item.text() and len(item.toolTip()) < len(item.text()):
                # tip 比正文短 → 用全文
                item.setToolTip(item.text())
        orig_set_item(row, col, item)

    table.setItem = set_item_with_tip  # type: ignore[method-assign]

    orig_headers = table.setHorizontalHeaderLabels

    def set_headers_with_tip(labels: list[str]) -> None:
        orig_headers(labels)
        _header_tips(table, list(labels))

    table.setHorizontalHeaderLabels = set_headers_with_tip  # type: ignore[method-assign]
    table._zezong_tip_attached = True  # type: ignore[attr-defined]
    refresh_table_tooltips(table)


def set_label_tip(label: QLabel, text: str) -> None:
    """设置标签文案，悬停可见全文。"""
    label.setText(text)
    label.setToolTip(text)


def wire_widget_tree(root: QWidget) -> int:
    """扫描整棵控件树，给所有 QTableWidget 挂上悬停全文。返回处理数量。"""
    install_smart_tooltips()
    tables = root.findChildren(QTableWidget)
    for t in tables:
        attach_table_tooltips(t)
    for lab in root.findChildren(QLabel):
        if lab.objectName() == "zzSmartTipBody":
            continue
        tip = (lab.toolTip() or "").strip()
        t = (lab.text() or "").strip()
        if tip:
            continue
        if t and len(t) > 12:
            lab.setToolTip(t)
    return len(tables)
