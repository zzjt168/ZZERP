#!/usr/bin/env python3
"""ZZHarness 模型守卫 — 初期只允许一个大型本地模型驻留。

背景：96GB 机器上 Qwen3-Coder-Next(≈44GB) + Qwen4-35B(≈35GB) 同时驻留会触发内存压力，
oMLX 反复 prefill 限流并最终退出（2026-12-19 01:24 事故）。

用法：
  python3 scripts/zzharness/model_guard.py            # 只检查并报告（默认）
  python3 scripts/zzharness/model_guard.py --stop     # 关闭多余的大模型进程
  python3 scripts/zzharness/model_guard.py --json     # 输出 JSON

哪些算「大型模型服务」：
  llama-server / omlx-server / mlx_lm.server / vllm，且 RSS ≥ 8GB；
  另外 llama-server 进程即使被换页到 0GB，只要在监听固定端口也计入候选。

保护规则：
  - oMLX（:18080）是主推理服务，默认保护，不停止
  - 仅当 --stop 时才停止其它大型模型进程
"""
from __future__ import annotations

import argparse
import json
import os
import signal
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from health_check import model_processes  # noqa: E402

PROTECTED_PATTERNS = ("omlx-server",)


def is_protected(p: dict) -> bool:
    return any(x in p["command"] for x in PROTECTED_PATTERNS) or p["pid"] == _omlx_pid()


def _omlx_pid() -> int | None:
    try:
        out = subprocess.check_output(["pgrep", "-f", "omlx-server"], text=True, errors="replace")
        return int(out.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


def main() -> int:
    ap = argparse.ArgumentParser(description="ZZHarness 模型守卫")
    ap.add_argument("--stop", action="store_true", help="停止多余的大模型进程")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    procs = model_processes()
    large = [p for p in procs if p["is_large"]]
    extras = [p for p in large if not is_protected(p)]
    all_llama = [p for p in procs if "llama-server" in p["command"]]

    report = {
        "large_count": len(large),
        "ok": len(large) <= 1,
        "large": large,
        "extras": extras,
        "stale_llama_servers": all_llama,
    }

    if a.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(f"大型模型进程数: {len(large)}（规则：≤1）")
        for p in procs:
            flag = "大型" if p["is_large"] else "小"
            print(f"  [{flag}] pid={p['pid']} {p['rss_gb']}GB {p['command'][:70]}")
        if len(large) > 1:
            print("⚠️ 超过 1 个大型模型驻留，存在内存压力风险")
        else:
            print("✅ 模型驻留符合规则")
        if all_llama:
            print(f"ℹ️ 发现 {len(all_llama)} 个 llama-server（可能为历史残留）")

    if a.stop:
        for p in extras:
            try:
                os.kill(p["pid"], signal.SIGTERM)
                print(f"已停止多余大模型 pid={p['pid']}")
            except ProcessLookupError:
                pass
            except PermissionError as e:
                print(f"无权限停止 pid={p['pid']}: {e}", file=sys.stderr)
        # 清理残留的 llama-server（无大内存占用但长期空转、占用端口的孤儿进程）
        for p in all_llama:
            try:
                os.kill(p["pid"], signal.SIGTERM)
                print(f"已清理残留 llama-server pid={p['pid']}")
            except ProcessLookupError:
                pass
            except Exception as e:  # noqa: BLE001
                print(f"清理 pid={p['pid']} 失败: {e}", file=sys.stderr)

    return 0 if len(large) <= 1 else 1


if __name__ == "__main__":
    sys.exit(main())
