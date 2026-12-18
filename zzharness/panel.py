"""ZZHarness 运行状态面板 — 只读，真实数据。

  GET /                → HTML 面板
  GET /harness/status  → JSON

数据来源全部落盘/实时探测，不依赖任何 AI 工具或模型：
  data/zzharness/status.json            health.run_health()
  data/zzharness/watchdog_state.json    watchdog 重启记录
  data/zzharness/tasks/*.json           统一任务登记
  data/zzharness/workers/*.json         AI 会话心跳
  data/zzharness/locks/*.lock           互斥锁
  provider /health                      引擎池真实状态（若存在）
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import config
from . import locks as locks_mod
from . import tasks as tasks_mod
from . import workers as workers_mod

PORT = int(os.environ.get("ZZHARNESS_PANEL_PORT", "18081"))


def _read_json(p: Path, default):
    try:
        return json.loads(p.read_text())
    except Exception:  # noqa: BLE001
        return default


def active_inference_conns(port: int = 18080) -> int:
    try:
        out = subprocess.check_output(["netstat", "-an"], text=True, errors="replace")
        return sum(
            1 for ln in out.splitlines()
            if f".{port} " in ln and "ESTABLISHED" in ln
        )
    except Exception:  # noqa: BLE001
        return 0


def _provider_engine(base_url: str) -> dict | None:
    try:
        with urllib.request.urlopen(f"{base_url.rstrip('/')}/health", timeout=3) as r:
            h = json.loads(r.read().decode())
        ep = h.get("engine_pool") or {}
        if not ep:
            return None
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
    st = _read_json(config.status_file(), {})
    wd = _read_json(config.watchdog_state_file(), {})

    engine = None
    for p in st.get("providers", []):
        eng = (p.get("detail") or {}).get("engine")
        if eng:
            engine = eng
            break
    if engine is None:
        for p in __import__("zzharness.providers", fromlist=["load_providers"]).load_providers():
            if p.get("kind") == "openai-compatible" and p.get("base_url"):
                engine = _provider_engine(p["base_url"])
                if engine:
                    break

    tasks = [
        {
            "task_id": t.get("task_id"),
            "state": t.get("state"),
            "goal": t.get("goal"),
            "next_step": t.get("next_step"),
            "owner": t.get("owner"),
            "updated_at": t.get("updated_at"),
        }
        for t in tasks_mod.list_tasks()[:20]
    ]
    workers = workers_mod.list_workers()
    lock_list = locks_mod.list_locks()

    return {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "harness_version": __import__("zzharness").__version__,
        "overall": st.get("overall", "unknown"),
        "issues": st.get("issues", []),
        "providers": [
            {
                "id": p.get("id"),
                "role": p.get("role"),
                "reachable": p.get("reachable"),
                "required": p.get("required"),
            }
            for p in st.get("providers", [])
        ],
        "inference_active": active_inference_conns(),
        "queue_available": False,
        "engine": engine,
        "memory": st.get("memory", {}),
        "context": st.get("context", {}),
        "model_processes": st.get("model_processes", []),
        "large_model_count": st.get("large_model_count", 0),
        "watchdog": {
            "restarts": wd.get("restarts", 0),
            "down_since": wd.get("down_since", ""),
            "last_check": wd.get("last_check", ""),
        },
        "tasks": tasks,
        "workers": [
            {
                "id": w.get("id"),
                "agent": w.get("agent"),
                "task_id": w.get("task_id"),
                "last_seen": w.get("last_seen"),
                "stale": w.get("stale"),
            }
            for w in workers
        ],
        "locks": [
            {"name": l.get("name"), "owner": l.get("owner"), "stale": l.get("stale"),
             "age_s": l.get("age_s")}
            for l in lock_list
        ],
    }


PAGE = """<!doctype html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>ZZHarness 运行状态</title>
<style>
 body{font-family:-apple-system,BlinkMacSystemFont,"PingFang SC",sans-serif;margin:0;background:#0f172a;color:#e2e8f0}
 .wrap{max-width:1080px;margin:0 auto;padding:20px}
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
 .card+.card{margin-top:14px}
</style></head><body><div class="wrap">
<h1>ZZHarness 运行状态</h1>
<div class="sub" id="ts">加载中…</div>
<div class="grid">
  <div class="card"><div class="label">系统状态</div><div class="val" id="overall">—</div></div>
  <div class="card"><div class="label">已加载模型</div><div class="val" id="loaded">—</div></div>
  <div class="card"><div class="label">模型内存</div><div class="val" id="mem">—</div></div>
  <div class="card"><div class="label">活跃推理连接</div><div class="val" id="conn">—</div></div>
  <div class="card"><div class="label">Watchdog 重启次数</div><div class="val" id="restarts">—</div></div>
  <div class="card"><div class="label">大模型进程数</div><div class="val" id="large">—</div></div>
  <div class="card"><div class="label">系统内存可用</div><div class="val" id="free">—</div></div>
  <div class="card"><div class="label">最近上下文使用</div><div class="val" id="ctx">—</div></div>
  <div class="card"><div class="label">当前故障</div><div class="val" id="issues">—</div></div>
</div>
<div class="card">
  <div class="label">任务登记（所有 AI 共用）</div>
  <table><thead><tr><th>任务</th><th>状态</th><th>目标</th><th>下一步</th><th>更新</th></tr></thead>
  <tbody id="tasks"><tr><td colspan="5" style="color:#64748b">加载中…</td></tr></tbody></table>
</div>
<div class="card">
  <div class="label">AI 会话 / 互斥锁</div>
  <table><thead><tr><th>会话</th><th>Agent</th><th>任务</th><th>最后心跳</th></tr></thead>
  <tbody id="workers"><tr><td colspan="4" style="color:#64748b">加载中…</td></tr></tbody></table>
  <table><thead><tr><th>锁</th><th>持有者</th><th>已占用(s)</th><th>状态</th></tr></thead>
  <tbody id="locks"><tr><td colspan="4" style="color:#64748b">加载中…</td></tr></tbody></table>
</div>
</div>
<script>
async function load(){
  const r = await fetch('/harness/status'); const d = await r.json();
  const $ = id => document.getElementById(id);
  $('ts').textContent = '更新时间 ' + d.generated_at + ' · v' + (d.harness_version||'');
  $('overall').innerHTML = d.overall==='ok' ? '<span class="ok">正常</span>' : (d.overall==='down' ? '<span class="bad">离线</span>' : '<span class="warn">'+d.overall+'</span>');
  const e = d.engine || {};
  $('loaded').textContent = (e.loaded_count ?? '—') + ' / ' + (e.model_count ?? '—');
  $('mem').textContent = e.current_model_memory_gb != null ? (e.current_model_memory_gb + ' / ' + e.ceiling_gb + ' GB') : '—';
  $('conn').textContent = d.inference_active + '（排队接口：引擎未提供）';
  $('restarts').textContent = d.watchdog.restarts ?? 0;
  $('large').innerHTML = (d.large_model_count > 1) ? '<span class="warn">'+d.large_model_count+'</span>' : (d.large_model_count ?? 0);
  $('free').innerHTML = (d.memory.free_percent != null ? d.memory.free_percent + '%' : '—');
  const cx = d.context || {};
  $('ctx').textContent = cx.context_ratio != null ? (Math.round(cx.context_ratio*100) + '% (' + cx.last_prompt_tokens + ')') : '—';
  const issues = d.issues || [];
  $('issues').innerHTML = issues.length ? '<span class="bad">'+issues.length+' 项</span>' : '<span class="ok">无</span>';
  if(issues.length){ $('issues').title = issues.join('；'); }
  const tb = $('tasks');
  tb.innerHTML = (d.tasks||[]).length ? d.tasks.map(t =>
    `<tr><td>${t.task_id||''}</td><td><span class="tag">${t.state||''}</span></td><td>${t.goal||''}</td><td>${t.next_step||''}</td><td>${t.updated_at||''}</td></tr>`
  ).join('') : '<tr><td colspan="5" style="color:#64748b">暂无任务</td></tr>';
  const wb = $('workers');
  wb.innerHTML = (d.workers||[]).length ? d.workers.map(w =>
    `<tr><td>${w.id||''}</td><td>${w.agent||''}</td><td>${w.task_id||''}</td><td>${w.last_seen||''}${w.stale?' <span class="warn">过期</span>':''}</td></tr>`
  ).join('') : '<tr><td colspan="4" style="color:#64748b">暂无会话</td></tr>';
  const lb = $('locks');
  lb.innerHTML = (d.locks||[]).length ? d.locks.map(l =>
    `<tr><td>${l.name||''}</td><td>${l.owner||''}</td><td>${l.age_s??''}</td><td>${l.stale?'<span class="warn">过期</span>':'<span class="ok">占用中</span>'}</td></tr>`
  ).join('') : '<tr><td colspan="4" style="color:#64748b">无锁</td></tr>';
}
load(); setInterval(load, 5000);
</script></body></html>
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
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


def serve(port: int | None = None) -> None:
    port = PORT if port is None else port
    srv = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"ZZHarness 状态面板: http://127.0.0.1:{port}/", flush=True)
    srv.serve_forever()
