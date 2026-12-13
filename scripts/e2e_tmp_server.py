#!/usr/bin/env python3
"""e2e 一次性服务：独立端口 + 临时资料库（含临时密码库、临时会话文件），不碰本机 :8765 和真实库。

用法：
  python scripts/e2e_tmp_server.py [--port 18791] [--user 陈犇] [--password e2e-old-pass]   （--password '' 则关闭登录密码，给不涉及改密的 e2e 用）
启动后打印 READY；Ctrl-C 或杀进程即结束，临时目录随进程退出清理。
登录名单 / 角色仍读真实资料库（只读）；密码库、ERP 库等写入都落在临时目录。
"""
from __future__ import annotations

import argparse
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=18791)
    ap.add_argument("--user", default="陈犇")
    ap.add_argument("--password", default="e2e-old-pass")
    args = ap.parse_args()

    from zezong import seal_mobile_server as srv
    from zezong.auth_passwords import set_password
    from zezong.config import load_config
    from zezong.session_store import SessionStore

    with tempfile.TemporaryDirectory(prefix="zz-e2e-") as tmp:
        cfg = load_config()
        cfg["data_hub"] = tmp
        cfg["reports_dir"] = str(Path(tmp) / "reports")
        cfg["seal_output_dir"] = str(Path(tmp) / "seals")
        cfg["database_path"] = str(Path(tmp) / "zezong.db")
        cfg.setdefault("access", {})["require_password"] = bool(args.password)
        if args.password:
            set_password(args.user, args.password, cfg)
        srv._cfg = lambda: cfg  # noqa: SLF001
        srv.SealMobileHandler.sessions = SessionStore(path=Path(tmp) / "sessions.local.json")
        print(f"READY port={args.port} tmp={tmp}", flush=True)
        srv.main(args.port)


if __name__ == "__main__":
    main()
