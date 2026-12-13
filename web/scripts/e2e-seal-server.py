"""合同盖章下载 e2e 的一次性后端：临时输出目录 + 固定测试 token，不碰真实资料库 / 管家婆。

用法（仓库根）：
  ZZERP_WEB_DIST=/tmp/zz-seal-dist .venv/bin/python web/scripts/e2e-seal-server.py [端口，默认 8799]
前端构建：cd web && node node_modules/vite/bin/vite.js build --base /web/ --outDir /tmp/zz-seal-dist
然后：node web/scripts/e2e-seal-download.mjs http://127.0.0.1:8799
"""
from __future__ import annotations

import sys
import tempfile
from http.server import ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from zezong import seal_mobile_server as srv  # noqa: E402
from zezong.session_store import SessionStore  # noqa: E402

TOKEN = "e2e-seal-token"
NAME = "tmppfr59lxk_已盖章_20261213_164630.png"
PNG = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000d49444154789c6360000002000001e221bc330000000049454e44ae426082"
)


def main() -> None:
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8799
    tmp = Path(tempfile.mkdtemp(prefix="zz-seal-e2e-"))
    out = tmp / "已盖章"
    out.mkdir()
    (out / NAME).write_bytes(PNG)
    srv.output_dir = lambda cfg=None: out
    srv._cfg = lambda: {}
    store = SessionStore(path=tmp / "sessions.json")
    store[TOKEN] = "陈犇"
    srv.SealMobileHandler.sessions = store
    httpd = ThreadingHTTPServer(("127.0.0.1", port), srv.SealMobileHandler)
    print(f"e2e seal server http://127.0.0.1:{port} token={TOKEN} dir={out}", flush=True)
    httpd.serve_forever()


if __name__ == "__main__":
    main()
