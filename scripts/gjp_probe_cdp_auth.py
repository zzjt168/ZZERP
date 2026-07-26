#!/usr/bin/env python3
"""Probe Graspishop Chrome CDP session for auth + try bill APIs."""
from __future__ import annotations

import json
import re
from pathlib import Path

from playwright.sync_api import sync_playwright

OUT = Path("/Users/admin/AI_Workspace/zezong-zhiguan/docs/gjp-learning")


def main() -> None:
    with sync_playwright() as p:
        browser = p.chromium.connect_over_cdp("http://127.0.0.1:9222")
        print("contexts", len(browser.contexts))
        if not browser.contexts:
            return
        ctx = browser.contexts[0]
        page = None
        for pg in ctx.pages:
            print("page", pg.url[:120])
            if "graspishop" in pg.url:
                page = pg
        if page is None:
            page = ctx.pages[0]

        data = page.evaluate(
            """() => {
          const out = {ls: {}, ss: {}, href: location.href};
          try {
            for (let i = 0; i < localStorage.length; i++) {
              const k = localStorage.key(i);
              out.ls[k] = localStorage.getItem(k);
            }
          } catch (e) { out.lsErr = String(e); }
          try {
            for (let i = 0; i < sessionStorage.length; i++) {
              const k = sessionStorage.key(i);
              out.ss[k] = sessionStorage.getItem(k);
            }
          } catch (e) { out.ssErr = String(e); }
          return out;
        }"""
        )
        print("href", data.get("href"))
        print("ls_keys", list(data.get("ls", {}).keys())[:40])
        interesting = {}
        for k, v in (data.get("ls") or {}).items():
            kl = k.lower()
            if any(x in kl for x in ("token", "esn", "auth", "login", "user", "company", "api")):
                s = str(v)
                interesting[k] = s if len(s) < 80 else s[:40] + f"...len{len(s)}"
        print("interesting", json.dumps(interesting, ensure_ascii=False, indent=2))

        # Try find token/esn in any ls value JSON
        token = esn = None
        for k, v in (data.get("ls") or {}).items():
            if not v:
                continue
            if "token" in k.lower() and len(str(v)) > 8 and "{" not in str(v):
                token = str(v).strip('"')
            try:
                obj = json.loads(v) if str(v).startswith("{") else None
            except Exception:
                obj = None
            if isinstance(obj, dict):
                token = token or obj.get("token") or obj.get("Token")
                esn = esn or obj.get("esn") or obj.get("ESN") or obj.get("Esn")
            # nested string search
            m = re.search(r'"token"\s*:\s*"([^"]+)"', str(v))
            if m and not token:
                token = m.group(1)
            m = re.search(r'"esn"\s*:\s*"([^"]+)"', str(v), re.I)
            if m and not esn:
                esn = m.group(1)

        print("token_found", bool(token), "esn_found", bool(esn))
        if token and esn:
            Path("/tmp/gjp_auth_probe.json").write_text(
                json.dumps({"token": token, "esn": esn}, ensure_ascii=False),
                encoding="utf-8",
            )
            print("wrote /tmp/gjp_auth_probe.json")


if __name__ == "__main__":
    main()
