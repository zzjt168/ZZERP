#!/usr/bin/env python3
"""从本机 Chrome/360 CDP 抓管家婆页面「图纸」。

两种模式：
  skeleton   — 主内容区 outerHTML + style_hints（喂 AI 轻量）
  singlefile — 近似 SingleFile：整页 HTML + 内联可读 CSS（保留布局皮肤）

管家婆是登录墙 SPA：wget/httrack/普通插件抓不到真页面。
必须用已登录 CDP（本脚本 = Puppeteer/Playwright 同路）。

用法：
  # 默认抓当前管家婆页签（skeleton）
  python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226

  # SingleFile 级
  python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226 --mode singlefile \\
    --route '#/sell/order/list' --name sell_order_list

  # 先核心 10 页，再全量
  python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226 --batch-priority --mode singlefile
  python3 scripts/gjp_capture_page_html.py --cdp http://127.0.0.1:9226 --batch-all --limit 40 --mode skeleton

输出：
  crawl4ai/html-skeletons/<name>.html
  crawl4ai/html-skeletons/<name>.meta.json
  crawl4ai/html-skeletons/<name>.full.html   # singlefile 模式另存
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

DEFAULT_OUT = Path(
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/html-skeletons"
)
CATALOG = Path(
    "/Users/admin/ai-hq/泽众人效管理系统/_系统/gjp-learning/crawl4ai/MENU_CATALOG.json"
)

CONTENT_SELECTORS = [
    ".main-container",
    ".el-main",
    "#app .content",
    "#app main",
    ".page-content",
    ".layout-content",
    ".app-main",
    "#app",
    "body",
]


def _http_json(url: str) -> Any:
    with urllib.request.urlopen(url, timeout=5) as r:
        return json.loads(r.read().decode("utf-8"))


def list_tabs(cdp_host: str) -> list[dict[str, Any]]:
    return _http_json(f"{cdp_host.rstrip('/')}/json/list")


def pick_gjp_tab(tabs: list[dict[str, Any]]) -> dict[str, Any] | None:
    gjp = [
        t
        for t in tabs
        if "graspishop.com" in (t.get("url") or "")
        and t.get("type") == "page"
        and t.get("webSocketDebuggerUrl")
    ]
    if not gjp:
        return None
    for t in gjp:
        u = t.get("url") or ""
        if "/login" not in u and "version/" in u:
            return t
    return gjp[0]


def pick_gjp_via_browser_target(cdp_host: str) -> dict[str, Any] | None:
    """json/list 有时漏页签；用 Browser WebSocket Target.getTargets 兜底。"""
    try:
        import websocket  # type: ignore
    except ImportError:
        return None
    try:
        ver = _http_json(f"{cdp_host.rstrip('/')}/json/version")
        bws = ver.get("webSocketDebuggerUrl")
        if not bws:
            return None
        ws = websocket.create_connection(bws, timeout=15)
        try:
            ws.send(json.dumps({"id": 1, "method": "Target.getTargets"}))
            deadline = time.time() + 10
            infos: list[dict[str, Any]] = []
            while time.time() < deadline:
                d = json.loads(ws.recv())
                if d.get("id") == 1:
                    infos = (d.get("result") or {}).get("targetInfos") or []
                    break
        finally:
            ws.close()
        cand = []
        for t in infos:
            u = t.get("url") or ""
            if "graspishop.com" not in u:
                continue
            if t.get("type") not in {"page", "iframe"}:
                continue
            cand.append(t)
        for t in cand:
            u = t.get("url") or ""
            if "/login" not in u and "version/" in u:
                # synthesize tab-like dict; attach later via browser
                return {
                    "title": t.get("title"),
                    "url": u,
                    "type": "page",
                    "targetId": t.get("targetId"),
                    "webSocketDebuggerUrl": None,
                    "_via_browser_target": True,
                    "_browser_ws": bws,
                }
        return None
    except Exception:
        return None


def cdp_eval_on_target(
    browser_ws: str,
    target_id: str,
    expression: str,
    *,
    await_promise: bool = True,
    timeout: float = 90,
) -> Any:
    """Attach to targetId then Runtime.evaluate (flatten session)."""
    try:
        import websocket  # type: ignore
    except ImportError as e:
        raise SystemExit("需要 websocket-client") from e
    ws = websocket.create_connection(browser_ws, timeout=timeout)
    mid = 0

    def call(method: str, params: dict | None = None, session: str | None = None) -> Any:
        nonlocal mid
        mid += 1
        payload: dict[str, Any] = {"id": mid, "method": method, "params": params or {}}
        if session:
            payload["sessionId"] = session
        ws.send(json.dumps(payload))
        deadline = time.time() + timeout
        while time.time() < deadline:
            d = json.loads(ws.recv())
            if d.get("id") == mid:
                if "error" in d:
                    raise RuntimeError(d["error"])
                return d.get("result")
        raise TimeoutError(method)

    try:
        att = call("Target.attachToTarget", {"targetId": target_id, "flatten": True})
        session = att["sessionId"]
        r = call(
            "Runtime.evaluate",
            {
                "expression": expression,
                "returnByValue": True,
                "awaitPromise": await_promise,
            },
            session=session,
        )
        result = (r or {}).get("result") or {}
        if result.get("subtype") == "error":
            raise RuntimeError(result.get("description") or result)
        return result.get("value")
    finally:
        ws.close()


def cdp_eval(ws_url: str, expression: str, await_promise: bool = True, timeout: float = 60) -> Any:
    try:
        import websocket  # type: ignore
    except ImportError as e:
        raise SystemExit("需要 websocket-client：pip install websocket-client\n" + str(e)) from e

    ws = websocket.create_connection(ws_url, timeout=timeout)
    try:
        msg_id = int(time.time() * 1000) % 1_000_000_000
        ws.send(
            json.dumps(
                {
                    "id": msg_id,
                    "method": "Runtime.evaluate",
                    "params": {
                        "expression": expression,
                        "returnByValue": True,
                        "awaitPromise": await_promise,
                    },
                }
            )
        )
        deadline = time.time() + timeout
        while time.time() < deadline:
            data = json.loads(ws.recv())
            if data.get("id") != msg_id:
                continue
            if "error" in data:
                raise RuntimeError(data["error"])
            result = data.get("result", {}).get("result", {})
            if result.get("subtype") == "error":
                raise RuntimeError(result.get("description") or result)
            return result.get("value")
        raise TimeoutError("CDP evaluate timeout")
    finally:
        ws.close()


CAPTURE_JS = r"""
(async (mode) => {
  const selectors = %SELECTORS%;
  const maxSkeleton = 450000;
  const maxFull = 1800000;
  const maxCss = 900000;

  // ---- collect CSS text from same-origin stylesheets ----
  let cssParts = [];
  let cssBytes = 0;
  for (const sheet of Array.from(document.styleSheets || [])) {
    try {
      const rules = sheet.cssRules || sheet.rules;
      if (!rules) continue;
      let chunk = '';
      for (const rule of Array.from(rules)) {
        chunk += rule.cssText + '\n';
        if (chunk.length > 200000) break;
      }
      if (chunk && cssBytes < maxCss) {
        cssParts.push('/* sheet: ' + (sheet.href || 'inline') + ' */\n' + chunk);
        cssBytes += chunk.length;
      }
    } catch (e) {
      // cross-origin — skip
    }
  }
  const cssText = cssParts.join('\n').slice(0, maxCss);

  // ---- content node ----
  let node = null;
  let used = '';
  for (const sel of selectors) {
    const el = document.querySelector(sel);
    if (el && (el.innerText || '').trim().length > 20) {
      node = el; used = sel; break;
    }
  }
  if (!node) { node = document.body; used = 'body'; }

  const clone = node.cloneNode(true);
  clone.querySelectorAll('script, noscript, iframe').forEach(n => n.remove());
  // keep <style> for singlefile; strip for skeleton
  if (mode !== 'singlefile') {
    clone.querySelectorAll('style, link').forEach(n => n.remove());
  }
  clone.querySelectorAll('svg').forEach(s => {
    if ((s.outerHTML || '').length > 2500) s.replaceWith(document.createComment('svg'));
  });

  let skeletonHtml = clone.outerHTML || '';
  if (skeletonHtml.length > maxSkeleton) {
    skeletonHtml = skeletonHtml.slice(0, maxSkeleton) + '\n<!-- truncated skeleton -->';
  }

  // SingleFile-ish document
  let fullHtml = '';
  if (mode === 'singlefile') {
    const headBits = [];
    headBits.push('<meta charset="utf-8"/>');
    headBits.push('<meta name="viewport" content="width=device-width, initial-scale=1"/>');
    headBits.push('<title>' + (document.title || '').replace(/</g,'') + '</title>');
    headBits.push('<style id="gjp-captured-css">\n' + cssText + '\n</style>');
    fullHtml = '<!DOCTYPE html><html><head>\n' + headBits.join('\n') +
      '\n</head><body data-gjp-capture="1" data-url="' + location.href.replace(/"/g,'') + '">\n' +
      skeletonHtml + '\n</body></html>';
    if (fullHtml.length > maxFull) {
      fullHtml = fullHtml.slice(0, maxFull) + '\n<!-- truncated full -->';
    }
  }

  const classes = new Set();
  clone.querySelectorAll('[class]').forEach(el => {
    String(el.className || '').split(/\s+/).filter(Boolean).slice(0, 8).forEach(c => classes.add(c));
  });

  const styleHints = [];
  const probe = document.querySelectorAll(
    'button, .el-button, .btn, input, .el-input, table, .el-table, .toolbar, .filter, .el-form, .el-pagination'
  );
  for (const el of Array.from(probe).slice(0, 50)) {
    const cs = getComputedStyle(el);
    styleHints.push({
      tag: el.tagName.toLowerCase(),
      class: String(el.className || '').slice(0, 120),
      text: (el.innerText || el.value || '').trim().slice(0, 40),
      display: cs.display,
      flexDirection: cs.flexDirection,
      width: cs.width,
      height: cs.height,
      backgroundColor: cs.backgroundColor,
      color: cs.color,
      fontSize: cs.fontSize,
      borderRadius: cs.borderRadius,
      margin: cs.margin,
      padding: cs.padding,
    });
  }

  return {
    url: location.href,
    title: document.title,
    selector: used,
    mode,
    html: skeletonHtml,
    html_len: skeletonHtml.length,
    full_html: fullHtml,
    full_html_len: fullHtml.length,
    css_len: cssText.length,
    class_sample: Array.from(classes).slice(0, 100),
    style_hints: styleHints,
  };
})(%MODE%)
""".replace("%SELECTORS%", json.dumps(CONTENT_SELECTORS))


NAV_JS = """
(async (hash) => {
  if (!hash) return location.href;
  if (!hash.startsWith('#')) hash = '#' + hash;
  if (location.hash === hash) {
    await new Promise(r => setTimeout(r, 800));
    return location.href;
  }
  location.hash = hash;
  await new Promise(r => setTimeout(r, 4000));
  return location.href;
})(%HASH%)
"""


def capture_one(
    ws_url: str | None,
    *,
    route: str = "",
    name: str = "",
    out_dir: Path,
    mode: str = "skeleton",
    browser_ws: str | None = None,
    target_id: str | None = None,
) -> dict[str, Any]:
    def _eval(expression: str, await_promise: bool = True, timeout: float = 90) -> Any:
        if browser_ws and target_id:
            return cdp_eval_on_target(
                browser_ws, target_id, expression, await_promise=await_promise, timeout=timeout
            )
        if not ws_url:
            raise RuntimeError("no ws_url / target")
        return cdp_eval(ws_url, expression, await_promise, timeout)

    if route:
        href = _eval(NAV_JS.replace("%HASH%", json.dumps(route)), True, 30)
        time.sleep(0.4)
    else:
        href = None

    expr = CAPTURE_JS.replace("%MODE%", json.dumps(mode))
    data = _eval(expr, True, 90)
    if not isinstance(data, dict) or not data.get("html"):
        raise RuntimeError(f"empty capture: {data}")

    url = data.get("url") or ""
    if not name:
        h = url.split("#", 1)[1] if "#" in url else "page"
        name = h.strip("/").replace("/", "_").replace(":", "").replace("*", "")[:80] or "page"

    out_dir.mkdir(parents=True, exist_ok=True)
    html_path = out_dir / f"{name}.html"
    meta_path = out_dir / f"{name}.meta.json"
    html_path.write_text(data["html"], encoding="utf-8")

    full_name = ""
    if mode == "singlefile" and data.get("full_html"):
        full_path = out_dir / f"{name}.full.html"
        full_path.write_text(data["full_html"], encoding="utf-8")
        full_name = full_path.name

    meta = {
        "captured_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "name": name,
        "mode": mode,
        "url": url,
        "nav_href": href,
        "title": data.get("title"),
        "selector": data.get("selector"),
        "html_len": data.get("html_len"),
        "css_len": data.get("css_len"),
        "full_html_len": data.get("full_html_len"),
        "html_file": html_path.name,
        "full_html_file": full_name,
        "class_sample": data.get("class_sample") or [],
        "style_hints": data.get("style_hints") or [],
        "feed_prompt_hint": (
            "严格按 HTML 标签层级与 class 还原；不要猜横竖排。"
            + (" 完整皮肤见 .full.html（内联 CSS）。" if full_name else "")
        ),
    }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return meta


def _batch(
    ws: str | None,
    names: list[str],
    pages: dict,
    out: Path,
    mode: str,
    *,
    browser_ws: str | None = None,
    target_id: str | None = None,
) -> int:
    ok = 0
    for name in names:
        p = pages.get(name) or {}
        route = p.get("route") or ""
        if name == "workSpace" and not route:
            route = "#/workSpace"
        if not route:
            print(f"skip {name}: no route")
            continue
        try:
            meta = capture_one(
                ws,
                route=route,
                name=name,
                out_dir=out,
                mode=mode,
                browser_ws=browser_ws,
                target_id=target_id,
            )
            print(
                f"ok {name} sel={meta.get('selector')} "
                f"html={meta.get('html_len')} css={meta.get('css_len')} full={meta.get('full_html_len')}"
            )
            ok += 1
        except Exception as e:
            print(f"fail {name}: {e}", file=sys.stderr)
        time.sleep(1.0)
    return ok


def main() -> int:
    ap = argparse.ArgumentParser(description="CDP capture GJP page HTML (SingleFile-like)")
    ap.add_argument("--cdp", default="http://127.0.0.1:9222", help="有登录态的 Chrome CDP（常用 9222）")
    ap.add_argument("--route", default="")
    ap.add_argument("--name", default="")
    ap.add_argument("--out", type=Path, default=DEFAULT_OUT)
    ap.add_argument("--mode", choices=("skeleton", "singlefile"), default="skeleton")
    ap.add_argument("--batch-priority", action="store_true")
    ap.add_argument("--batch-all", action="store_true")
    ap.add_argument("--limit", type=int, default=0, help="batch-all 最多抓几页（0=不限）")
    args = ap.parse_args()

    try:
        tabs = list_tabs(args.cdp)
    except Exception as e:
        print(f"无法连接 CDP {args.cdp}: {e}", file=sys.stderr)
        print("先跑: bash scripts/gjp_chrome_cdp.sh 9226   然后微信登录管家婆", file=sys.stderr)
        return 2

    tab = pick_gjp_tab(tabs)
    browser_ws = None
    target_id = None
    ws_url = None
    if tab and tab.get("webSocketDebuggerUrl"):
        ws_url = tab["webSocketDebuggerUrl"]
    else:
        tab = pick_gjp_via_browser_target(args.cdp)
        if tab:
            browser_ws = tab.get("_browser_ws")
            target_id = tab.get("targetId")
            print(f"via Target.getTargets: {(tab.get('title') or '')[:40]}")

    if not tab or (not ws_url and not (browser_ws and target_id)):
        print("没有已登录的 graspishop 页签。请先打开管家婆工作台。", file=sys.stderr)
        for t in tabs[:15]:
            print(" -", (t.get("title") or "")[:40], (t.get("url") or "")[:90], file=sys.stderr)
        return 3

    u = tab.get("url") or ""
    print(f"attach: {(tab.get('title') or '')[:40]} | {u[:100]}")
    print(f"mode={args.mode}")

    cat = json.loads(CATALOG.read_text(encoding="utf-8")) if CATALOG.exists() else {}
    pages = {p["id"]: p for p in cat.get("pages") or []}
    pages.setdefault("workSpace", {"route": "#/workSpace", "id": "workSpace"})

    if args.batch_priority:
        names = ["workSpace"] + list(
            cat.get("priority_html_capture")
            or ["sell_order_list", "purchase_order_list"]
        )
        # dedupe
        seen: set[str] = set()
        names = [n for n in names if not (n in seen or seen.add(n))]
        ok = _batch(
            ws_url, names, pages, args.out, args.mode, browser_ws=browser_ws, target_id=target_id
        )
        print(f"batch-priority done {ok}/{len(names)} → {args.out}")
        return 0 if ok else 1

    if args.batch_all:
        names = [p["id"] for p in cat.get("pages") or [] if p.get("route")]
        if args.limit > 0:
            names = names[: args.limit]
        ok = _batch(
            ws_url, names, pages, args.out, args.mode, browser_ws=browser_ws, target_id=target_id
        )
        print(f"batch-all done {ok}/{len(names)} → {args.out}")
        return 0 if ok else 1

    meta = capture_one(
        ws_url,
        route=args.route,
        name=args.name,
        out_dir=args.out,
        mode=args.mode,
        browser_ws=browser_ws,
        target_id=target_id,
    )
    print(
        json.dumps(
            {
                k: meta[k]
                for k in ("name", "url", "selector", "html_len", "css_len", "full_html_file")
                if k in meta
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    print(f"→ {args.out / meta['html_file']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
