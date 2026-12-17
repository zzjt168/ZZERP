"""ZZERP · 多端统一品牌（SSOT）。

手机（安卓 / 鸿蒙 / iOS Safari）与 Mac 共用同一套色板与命名。
改这里 → 同步 brand.css（Web）与 mac_qss()（PyQt）。
"""
from __future__ import annotations

# —— 品牌命名 ——
BRAND_NAME = "ZZERP"
BRAND_TAGLINE = "制造企业数字化伙伴"
BRAND_MAC_SUB = "集团指挥台"
BRAND_MOBILE_SUB = "手机工作台 · 部门权限"

# —— 色板（企业蓝，忌红壳/紫渐变）——
BLUE = "#1E3A8A"  # 主品牌 / 顶栏
BLUE2 = "#2563EB"  # 主按钮 / 选中强调
BLUE_SOFT = "#DBEAFE"  # 选中底
BLUE_BANNER = "#EFF6FF"
BLUE_BANNER_LINE = "#BFDBFE"
TEAL = "#0D9488"  # 次要成功 / 选章
RED = "#DC2626"  # 危险操作（盖章）
RED_TEXT = "#B91C1C"
OK = "#065F46"
WARN = "#B45309"
OK_ICON = "#15803D"

BG = "#F3F4F6"  # 页面灰底
CARD = "#FFFFFF"
INK = "#111827"
INK2 = "#1A1A1A"
MUTED = "#374151"  # 次要说明字（够深，忌浅灰）
MUTED2 = "#1F2937"  # 提示/副文案
LINE = "#E5E7EB"
LINE2 = "#D1D5DB"
SURFACE = "#F8FAFC"
HOVER = "#EEF2FF"
PRESS = "#E0E7FF"

TIP_BG = "#FFFBEB"
TIP_LINE = "#F59E0B"

RADIUS_SM = "6px"
RADIUS_MD = "10px"
RADIUS_LG = "14px"

FONT_CN = '"PingFang SC", "Hiragino Sans GB", "Noto Sans SC", "Microsoft YaHei", sans-serif'


def css_vars() -> str:
    """写入 :root，供 brand.css / 内联复用。"""
    return f"""
:root {{
  --zz-blue: {BLUE};
  --zz-blue2: {BLUE2};
  --zz-blue-soft: {BLUE_SOFT};
  --zz-banner: {BLUE_BANNER};
  --zz-banner-line: {BLUE_BANNER_LINE};
  --zz-teal: {TEAL};
  --zz-red: {RED};
  --zz-red-text: {RED_TEXT};
  --zz-ok: {OK};
  --zz-warn: {WARN};
  --zz-bg: {BG};
  --zz-card: {CARD};
  --zz-ink: {INK};
  --zz-muted: {MUTED};
  --zz-line: {LINE};
  --zz-line2: {LINE2};
  --zz-surface: {SURFACE};
  --zz-radius: {RADIUS_LG};
  --zz-font: {FONT_CN};
}}
""".strip()


def mac_qss() -> str:
    """PyQt Fusion 全局样式 —— 视觉对齐手机端。"""
    return f"""
        QWidget {{
            background-color: {CARD};
            color: {INK2};
            font-size: 13px;
            font-family: {FONT_CN};
        }}
        QMainWindow {{
            background: {BG};
        }}
        QTabWidget::pane {{
            background: {CARD};
            border: 1px solid {LINE};
            border-radius: {RADIUS_SM};
        }}
        QTabBar::tab {{
            background: {BG};
            color: {INK2};
            padding: 8px 16px;
            margin-right: 2px;
            border-top-left-radius: {RADIUS_SM};
            border-top-right-radius: {RADIUS_SM};
        }}
        QTabBar::tab:selected {{
            background: {CARD};
            font-weight: 600;
            border-bottom: 2px solid {BLUE2};
            color: {BLUE};
        }}
        QPushButton {{
            background: {SURFACE};
            border: 1px solid {LINE2};
            border-radius: {RADIUS_SM};
            padding: 7px 14px;
            color: {INK2};
        }}
        QPushButton:hover {{ background: {HOVER}; }}
        QPushButton:pressed {{ background: {PRESS}; }}
        QPushButton#zzPrimary {{
            background: {BLUE2};
            color: #FFFFFF;
            border: none;
            font-weight: 600;
        }}
        QPushButton#zzPrimary:hover {{ background: {BLUE}; }}
        QPushButton#zzDanger {{
            background: {RED};
            color: #FFFFFF;
            border: none;
            font-weight: 600;
        }}
        QPushButton#zzDanger:hover {{ background: {RED_TEXT}; }}
        QTextEdit, QPlainTextEdit, QLineEdit, QSpinBox, QDoubleSpinBox, QDateEdit, QComboBox {{
            background: {CARD};
            border: 1px solid {LINE2};
            border-radius: 4px;
            padding: 4px 6px;
            selection-background-color: {BLUE_SOFT};
        }}
        QHeaderView::section {{
            background: {BG};
            color: {INK2};
            padding: 6px;
            border: none;
            border-right: 1px solid {LINE};
            border-bottom: 1px solid {LINE2};
            font-weight: 600;
        }}
        QTableWidget {{
            background: {CARD};
            alternate-background-color: {BG};
            gridline-color: {LINE};
            color: {INK2};
            selection-background-color: {BLUE_SOFT};
            selection-color: {INK2};
        }}
        QTableWidget::item {{ padding: 2px; }}
        /* 原生 tip 仅作兜底；主路径走 ui_tips 智能悬停窗 */
        QToolTip {{
            color: {INK};
            background-color: {TIP_BG};
            border: 1px solid {TIP_LINE};
            padding: 8px;
            font-size: 13px;
        }}
        QScrollBar:vertical {{ background: #F9FAFB; width: 10px; }}
        QScrollBar::handle:vertical {{ background: {LINE2}; border-radius: 4px; }}
        QLabel {{ background: transparent; }}
        QSplitter::handle {{ background: {LINE}; }}
        QListWidget#zzNav {{
            border: 1px solid {LINE};
            background: {SURFACE};
            border-radius: {RADIUS_SM};
            outline: none;
        }}
        QListWidget#zzNav::item {{
            padding: 11px 14px;
            border-radius: 4px;
            margin: 2px 4px;
        }}
        QListWidget#zzNav::item:selected {{
            background: {BLUE_SOFT};
            color: {BLUE};
            font-weight: 600;
        }}
        QFrame#zzTopBar {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                stop:0 {BLUE}, stop:1 {BLUE2});
            border: none;
            border-radius: 0px;
        }}
        QFrame#zzTopBar QLabel {{
            color: #FFFFFF;
            background: transparent;
        }}
        QFrame#zzTopBar QPushButton {{
            background: rgba(255,255,255,0.14);
            color: #FFFFFF;
            border: 1px solid rgba(255,255,255,0.28);
        }}
        QFrame#zzTopBar QPushButton:hover {{
            background: rgba(255,255,255,0.24);
        }}
        QFrame#zzTopBar QDateEdit, QFrame#zzTopBar QDoubleSpinBox {{
            background: rgba(255,255,255,0.92);
            color: {INK};
            border: none;
            min-height: 24px;
        }}
        QFrame#zzBanner {{
            background: {BLUE_BANNER};
            border: 1px solid {BLUE_BANNER_LINE};
            border-radius: {RADIUS_MD};
            padding: 10px 12px;
            color: {BLUE};
        }}
        QFrame#zzTile {{
            background: {CARD};
            border: 1px solid {LINE};
            border-radius: {RADIUS_LG};
        }}
        QFrame#zzTile:hover {{
            border: 1px solid {BLUE2};
            background: {BLUE_BANNER};
        }}
        """
