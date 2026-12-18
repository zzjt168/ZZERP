#!/usr/bin/env python3
"""ZZHarness 运行状态面板 — 只读，真实数据。

监听 127.0.0.1:18081
  GET /                → HTML 面板
  GET /harness/status  → JSON

数据来源：
  data/zzharness/status.json         健康检查结果
  data/zzharness/watchdog_state.json 重启次数/故障起点
  data/zzharness/checkpoints/*.json  任务检查点
  oMLX /health                       引擎池真实状态
"""
from __future__ import annotations

import json
import os
import socket
import subprocess
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DIR = ROOT / "data" / "zzharness"
STATUS = DIR / "status.json"
WD = DIR / "watchdog_state.json"
CKPT = DIR / "checkpoints"
OMLX_URL = os.environ.get("ZZHARNESS_OMLX_URL", "http://127.0.0.1:18080")
PORT = int(os.environ.get("ZZHARNESS_PANEL_PORT", "18081"))


def read_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return default


def active_conns(port: int = 18080) -> int:
    try:
        out = subprocess.check_output(["netstat", "-an"], text=True, errors="replace")
        return sum(
            1 for ln in out.splitlines()
            if f".{port} " in ln and "ESTABLISHED" in ln
        )
    except Exception:  # noqa: BLE001
        return 0


def omlx_engine() -> dict | None:
    try:
        req = urllib.request.Request(f"{OMLX_URL}/health")
        with urllib.request.urlopen(req, timeout=3) as r:
            h = json.loads(r.read().decode())
        ep = h.get("engine_pool") or {}
        return {
            "loaded_count": ep.get("loaded_count"),
            "model_count": ep.get("model_count"),
            "current_model_memory_gb": round((ep.get("current_model_memory") or 0) / 1024**3, 1),
            "ceiling_gb": round((ep.get("final_ceiling") or 0) / 1024**3, 1),
            "default_model": h.get("default_model"),
        }
    except Exception:  # noqa: BLE001
        return None


def build_status() -> dict:
    st = read_json(STATUS, {})
    wd = read_json(WD, {})
    checkpoints = []
    if CKPT.exists():
        for p in sorted(CKPT.glob("*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:20]:
            d = read_json(p, {})
            checkpoints.append({
                "task_id": d.get("task_id"),
                "state": d.get("state"),
                "goal": d.get("goal"),
                "next_step": d.get("next_step"),
                "updated_at": d.get("updated_at"),
            })
    eng = omlx_engine()
    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "overall": st.get("overall", "unknown"),
        "issues": st.get("issues", []),
        "omlx_reachable": (st.get("omlx") or {}).get("reachable", False),
        "engine": eng or (st.get("omlx") or {}).get("engine"),
        "inference_active": active_conns(18080),
        "queue_available": False,
        "memory": st.get("memory", {}),
        "context": st.get("context", {}),
        "model_processes": st.get("model_processes", []),
        "large_model_count": st.get("large_model_count", 0),
        "watchdog": {
            "restarts": wd.get("restarts", 0),
            "down_since": wd.get("down_since", ""),
            "last_check": wd.get("last_check", ""),
        },
        "checkpoints": checkpoints,
    }


PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZZHarness 运行状态</title>
<style>
 body{font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;margin:0;background:#0f172a;color:#e2e8f0}
 .wrap{max-width:960px;margin:0 auto;padding:20px}
 h1{font-size:20px;margin:0 0 4px}
 .sub{color:#94a3b8;font-size:12px;margin-bottom:16px}
 .grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
 .card{background:#1e293b;border:1px solid #334155;border-radius:12px;padding:14px}
 .label{font-size:12px;color:#94a3b8;margin-bottom:6px}
 .val{font-size:22px;font-weight:600}
 .ok{color:#4ade80}.warn{color:#fbbf24}.bad{color:#f87171}
 table{width:100%;border-collapse:collapse;font-size:13px;margin-top:8px}
 th,td{text-align:left;padding:8px;border-bottom:1px solid #334155}
 th{color:#94a3b8;font-weight:500}
 .tag{display:inline-block;padding:2px 8px;border-radius:999px;background:#334155;font-size:12px}
</style></head><body><div class="wrap">
<h1>ZZHarness 运行状态</h1>
<div class="sub" id="ts">加载中…</div>
<div class="grid">
  <div class="card"><div class="label">oMLX 推理服务</div><div class="val" id="omlx">—</div></div>
  <div class="card"><div class="label">已加载模型</div><div class="val" id="loaded">—</div></div>
  <div class="card"><div class="label">模型内存</div><div class="val" id="mem">—</div></div>
  <div class="card"><div class="label">活跃推理连接</div><div class="val" id="conn">—</div></div>
  <div class="card"><div class="label">Watchdog 重启次数</div><div class="val" id="restarts">—</div></div>
  <div class="card"><div class="label">大模型进程数</div><div class="val" id="large">—</div></div>
  <div class="card"><div class="label">系统内存可用</div><div class="val" id="free">—</div></div>
  <div class="card"><div class="label">最近上下文使用</div><div class="val" id="ctx">—</div></div>
  <div class="card"><div class="label">当前故障</div><div class="val" id="issues">—</div></div>
</div>
<div class="card" style="margin-top:14px">
  <div class="label">最近任务检查点</div>
  <table><thead><tr><th>任务</th><th>状态</th><th>目标</th><th>下一步</th><th>更新</th></tr></thead>
  <tbody id="ckpt"><tr><td colspan="5" style="color:#64748b">加载中…</td></tr></tbody></table>
</div>
</div>
<script>
async function load(){
  const r = await fetch('/harness/status'); const d = await r.json();
  const $ = id => document.getElementById(id);
  $('ts').textContent = '更新时间 ' + d.generated_at;
  $('omlx').innerHTML = d.omlx_reachable ? '<span class="ok">在线</span>' : '<span class="bad">离线</span>';
  const e = d.engine || {};
  $('loaded').innerHTML = (e.loaded_count ?? '—') + ' / ' + (e.model_count ?? '—');
  $('mem').textContent = e.current_model_memory_gb != null ? (e.current_model_memory_gb + ' / ' + e.ceiling_gb + ' GB') : '—';
  $('conn').textContent = d.inference_active + '（排队接口：oMLX 未提供）';
  $('restarts').textContent = d.watchdog.restarts ?? 0;
  $('large').innerHTML = (d.large_model_count > 1) ? '<span class="warn">'+d.large_model_count+'</span>' : (d.large_model_count ?? 0);
  $('free').innerHTML = (d.memory.free_percent != null ? d.memory.free_percent + '%' : '—');
  const cx = d.context || {};
  $('ctx').textContent = cx.context_ratio != null ? (Math.round(cx.context_ratio*100) + '% (' + cx.last_prompt_tokens + ')') : '—';
  const issues = d.issues || [];
  $('issues').innerHTML = issues.length ? '<span class="bad">'+issues.length+' 项</span>' : '<span class="ok">无</span>';
  const tb = $('ckpt');
  tb.innerHTML = (d.checkpoints||[]).length ? d.checkpoints.map(c =>
    `<tr><td>${c.task_id||''}</td><td><span class="tag">${c.state||''}</span></td><td>${c.goal||''}</td><td>${c.next_step||''}</td><td>${c.updated_at||''}</td></tr>`
  ).join('') : '<tr><td colspan="5" style="color:#64748b">暂无检查点</td></tr>';
  if(issues.length){ $('issues').title = issues.join('；'); }
}
load(); setInterval(load, 5000);
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):  # 静默
        return

    def _send(self, code: int, body: bytes, ctype: str):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path.startswith("/harness/status"):
            body = json.dumps(build_status(), ensure_ascii=False).encode()
            self._send(200, body, "application/json; charset=utf-8")
        elif self.path in ("/", "/harness", "/index.html"):
            self._send(200, PAGE.encode(), "text/html; charset=utf-8")
        else:
            self._send(404, b'{"error":"not found"}', "application/json")


def main():
    srv = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    print(f"ZZHarness 状态面板: http://127.0.0.1:{PORT}/")
    srv.serve_forever()


if __name__ == "__main__":
    main()
