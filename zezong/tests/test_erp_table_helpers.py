"""ErpTable helpers (fmtMoney / statusTag / escape) — Node 跑静态脚本。"""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ERP_TABLE = ROOT / "zezong" / "static" / "erp_table.js"


def test_erp_table_js_exists():
    assert ERP_TABLE.is_file(), f"missing {ERP_TABLE}"


def test_erp_table_helpers_via_node():
    node = shutil.which("node")
    assert node, "node not found"
    script = r"""
const fs = require('fs');
const vm = require('vm');
const code = fs.readFileSync(process.argv[1], 'utf8');
const ctx = { window: {}, globalThis: {} };
ctx.window = ctx;
vm.runInNewContext(code, ctx);
const ET = ctx.ErpTable;
if (!ET) throw new Error('ErpTable missing');
const money = ET.fmtMoney(1234.5);
if (!String(money).includes('1,234.50')) throw new Error('fmtMoney=' + money);
if (ET.escapeHtml('<b>') !== '&lt;b&gt;') throw new Error('escapeHtml');
const done = ET.statusTag('已完成');
if (!done.includes('erp-status-success')) throw new Error('status done');
const posted = ET.statusTag('已过账');
if (!posted.includes('erp-status-warn')) throw new Error('status posted');
const draft = ET.statusTag('草稿');
if (!draft.includes('erp-status-muted')) throw new Error('status draft');
const audit = ET.statusTag('待审核');
if (!audit.includes('erp-status-info')) throw new Error('status audit');
const xss = ET.statusTag('<img src=x onerror=alert(1)>');
if (xss.includes('<img') || !xss.includes('&lt;img')) throw new Error('xss');
console.log('ok');
"""
    proc = subprocess.run(
        [node, "-e", script, str(ERP_TABLE)],
        cwd=str(ROOT),
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stdout + "\n" + proc.stderr
    assert "ok" in proc.stdout


def test_so_density_assets_linked():
    html = (ROOT / "zezong" / "static" / "gjp_web.html").read_text(encoding="utf-8")
    assert "tokens.css?v=" in html
    assert "erp_table.css?v=" in html
    assert "erp_table.js?v=" in html
    assert "20261212hig1" in html
    js = (ROOT / "zezong" / "static" / "gjp_web.js").read_text(encoding="utf-8")
    assert "function renderSoDocsTable" in js
    assert "收款金额" in js
    css = (ROOT / "zezong" / "static" / "tokens.css").read_text(encoding="utf-8")
    assert "--row-h: 48px" in css
    assert "--head-h: 44px" in css
    assert "--zz-surface:" in css
    assert "--zz-text-secondary: #6b6b6b" in css
    assert 'prefers-color-scheme: dark' in css
    table_css = (ROOT / "zezong" / "static" / "erp_table.css").read_text(encoding="utf-8")
    assert "font-size: var(--zz-fs-14)" in table_css
    assert "background: var(--zz-surface)" in table_css
    assert "background: #fff" not in table_css
    assert 'id="panelDocNew"' in html or "panel-doc-new" in html
    assert "对齐管家婆：" not in html.split('id="panelDocNew"', 1)[-1].split('id="panelDocDetail"', 1)[0]
