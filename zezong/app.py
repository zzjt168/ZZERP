from __future__ import annotations

import sys

from PyQt6.QtWidgets import QApplication

from .brand import BRAND_NAME, mac_qss
from .config import load_config
from .main_window import MainWindow


def main() -> int:
    cfg = load_config()
    app = QApplication(sys.argv)
    app.setApplicationName(cfg.get("app_name") or BRAND_NAME)
    app.setStyle("Fusion")
    app.setStyleSheet(mac_qss())
    from .ui_tips import install_smart_tooltips

    # 全局智能悬停：贴边翻转、长文换行，避免系统 tip 裁切
    install_smart_tooltips(app)
    from .login_dialog import ensure_login

    if not ensure_login(cfg):
        return 0
    win = MainWindow(cfg)
    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
