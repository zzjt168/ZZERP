#!/usr/bin/env python3
"""定时增量：网页列表 + 空明细（不依赖 Excel 导出）。

LaunchAgent / cron:
  PYTHONPATH=. /path/to/.venv/bin/python -m zezong.gjp_auto_sync

失败会自动重试（默认 3 次，间隔 45s），并把醒目告警写到
  /tmp/gjp_auto_sync.log 与 data_hub/_系统/sync_alert.json
（首页条幅 / 消息中心可读；不接付费通知服务）。
"""
from __future__ import annotations

import json
import os
import signal
import sys
import time
from datetime import datetime
from pathlib import Path

# 低优先级，避免抢占前台资源
# LaunchAgent plist 已设 Nice；os.nice 在 macOS LaunchAgent 上下文中可能因
# SIP/entitlement 限制失败（PermissionError），不影响实际功能
try:
    os.nice(19)
except PermissionError:
    pass

# allow `python scripts/...` and `python -m`
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from zezong.config import load_config
from zezong.gjp_one_click import incremental_sync
from zezong.gjp_web_client import (
    SessionExpiredError,
    clear_sync_alert,
    probe_session,
    write_sync_alert,
)


def _refresh_main_account_session(cfg: dict) -> dict:
    """17:30 窗优先用主账号密码换会话，避免网页 JWT 过期。"""
    try:
        from zezong.gjp_main_account_login import ensure_session_via_main_account

        return ensure_session_via_main_account(cfg)
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}"}

LOG = Path("/tmp/gjp_auto_sync.log")
LOCK_FILE = "/tmp/gjp_auto_sync.lock"
LOCK_MAX_AGE = 7200  # 2 小时，超过视为僵尸锁
DEFAULT_HUB = "/Users/kk/zzerp/data"
MAX_ATTEMPTS = max(1, int(os.environ.get("GJP_SYNC_RETRIES", "3") or 3))
RETRY_SLEEP_SEC = max(5, int(os.environ.get("GJP_SYNC_RETRY_SLEEP", "45") or 45))


def _acquire_lock() -> bool:
    """尝试获取锁文件。已有锁且不超过 2h 返回 False；僵尸锁强制获取。"""
    lock_path = Path(LOCK_FILE)
    if lock_path.exists():
        age = time.time() - lock_path.stat().st_mtime
        if age < LOCK_MAX_AGE:
            return False
        # 僵尸锁，删掉重来
        lock_path.unlink(missing_ok=True)
    lock_path.write_text(str(os.getpid()))
    return True


def _release_lock() -> None:
    Path(LOCK_FILE).unlink(missing_ok=True)


def _timeout_handler(signum, frame):
    raise TimeoutError("gjp_auto_sync 运行超过 10 分钟，强制终止")


def _log(line: str) -> None:
    print(line, end="" if line.endswith("\n") else "\n", flush=True)
    try:
        with LOG.open("a", encoding="utf-8") as f:
            f.write(line if line.endswith("\n") else line + "\n")
    except OSError:
        pass


def _result_failed(result: dict) -> tuple[bool, str, bool]:
    """返回 (failed, reason, session_expired)。"""
    if not isinstance(result, dict):
        return True, "empty_result", False
    live = result.get("live") if isinstance(result.get("live"), dict) else {}
    pending = result.get("pending") if isinstance(result.get("pending"), dict) else {}
    if live.get("session_expired") or pending.get("session_expired"):
        return True, str(live.get("error") or pending.get("error") or "会话失效"), True
    err = str(live.get("error") or pending.get("error") or "")
    if "登录已经失效" in err or "RetCode=-11" in err or "RetCode -11" in err:
        return True, err or "会话失效", True
    if result.get("ok") is False:
        return True, str(result.get("summary") or err or "sync_failed"), False
    if live.get("ok") is False and result.get("session_ok") is False:
        return True, err or "无网页会话", True
    return False, "", False


def _write_last_auto(cfg: dict, started: str, result: dict, *, attempts: int) -> None:
    hub = Path(cfg.get("data_hub") or DEFAULT_HUB)
    try:
        (hub / "_系统" / "last_auto_sync.json").write_text(
            json.dumps(
                {
                    "at": started,
                    "ok": result.get("ok"),
                    "summary": result.get("summary"),
                    "coverage": result.get("coverage"),
                    "pending": result.get("pending"),
                    "attempts": attempts,
                    "live": {
                        "ok": (result.get("live") or {}).get("ok"),
                        "error": (result.get("live") or {}).get("error"),
                        "session_expired": (result.get("live") or {}).get("session_expired"),
                        "results": (result.get("live") or {}).get("results"),
                    },
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf-8",
        )
    except OSError:
        pass


def main() -> int:
    if not _acquire_lock():
        _log(f"[SKIP] 锁文件存在且未过期，跳过 {datetime.now().isoformat(timespec='seconds')}\n")
        return 0

    # 总超时：含重试；默认约 12 分钟
    total_timeout = max(600, MAX_ATTEMPTS * 180)
    signal.signal(signal.SIGALRM, _timeout_handler)
    signal.alarm(total_timeout)

    try:
        cfg = load_config()
        started = datetime.now().isoformat(timespec="seconds")

        # 跳过主账号会话刷新（避免管家婆服务器端频繁登录限制）
        # 直接使用现有的网页会话（gjp_web_session.local.json）
        # refresh = _refresh_main_account_session(cfg)
        # if refresh.get("ok"):
        #     _log(
        #         f"[AUTH] main_account login ok phone={refresh.get('phone')} "
        #         f"api={refresh.get('api_base')} token_len={refresh.get('token_len')}\n"
        #     )
        # elif not refresh.get("skipped"):
        #     _log(f"[AUTH] main_account login fail: {refresh.get('error')}\n")
        _log("[AUTH] skip main_account refresh (use existing web session)\n")

        # 开跑前探针：失效则立刻告警，仍进入重试（会话可能中途被人刷新）
        probe = probe_session(cfg, timeout=10)
        if probe.get("expired"):
            _log(
                f"[ALERT] ★★★ 管家婆会话失效 RetCode={probe.get('code')} "
                f"{probe.get('message')} — 检查本机 gjp_main_account.local.json 或右侧重登 ★★★\n"
            )

        last_result: dict = {}
        last_reason = ""
        session_expired = bool(probe.get("expired"))
        ok = False

        for attempt in range(1, MAX_ATTEMPTS + 1):
            t0 = time.time()
            _log(f"[TRY] attempt={attempt}/{MAX_ATTEMPTS} at={datetime.now().isoformat(timespec='seconds')}\n")
            try:
                # 每轮先探针：失效则本轮不跑全量增量（避免假成功/空转重算）
                round_probe = probe_session(cfg, timeout=10) if attempt > 1 else probe
                if round_probe.get("expired"):
                    result = {
                        "ok": False,
                        "summary": f"会话失效 RetCode={round_probe.get('code')} {round_probe.get('message')}",
                        "session_ok": False,
                        "live": {
                            "ok": False,
                            "error": str(round_probe.get("message") or "登录已经失效"),
                            "session_expired": True,
                            "code": round_probe.get("code"),
                        },
                    }
                else:
                    result = incremental_sync(cfg)
            except SessionExpiredError as e:
                result = {
                    "ok": False,
                    "summary": str(e),
                    "session_ok": False,
                    "live": {"ok": False, "error": str(e), "session_expired": True, "code": getattr(e, "code", -11)},
                }
            except Exception as e:  # noqa: BLE001
                result = {
                    "ok": False,
                    "summary": f"{type(e).__name__}: {e}"[:300],
                    "live": {"ok": False, "error": f"{type(e).__name__}: {e}"[:300]},
                }

            elapsed = time.time() - t0
            last_result = result
            failed, reason, sess_dead = _result_failed(result)
            session_expired = session_expired or sess_dead
            last_reason = reason
            _log(
                f"{started} attempt={attempt} ok={result.get('ok')} "
                f"failed={failed} elapsed={elapsed:.1f}s {result.get('summary')}\n"
            )
            try:
                with LOG.open("a", encoding="utf-8") as f:
                    f.write(json.dumps({"coverage": result.get("coverage")}, ensure_ascii=False) + "\n")
                    f.write(
                        json.dumps(
                            {"elapsed_sec": round(elapsed, 1), "attempt": attempt, "reason": reason},
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
            except OSError:
                pass

            if not failed:
                ok = True
                clear_sync_alert(cfg)
                break

            if attempt < MAX_ATTEMPTS:
                _log(f"[RETRY] sleep {RETRY_SLEEP_SEC}s after fail: {reason[:160]}\n")
                time.sleep(RETRY_SLEEP_SEC)

        _write_last_auto(cfg, started, last_result, attempts=MAX_ATTEMPTS if not ok else attempt)

        if not ok:
            title = "管家婆复制同步失败"
            action = (
                "请只在 Cursor 右侧浏览器重新登录 graspishop，导出 token/esn 到 "
                "_系统/gjp_web_session.local.json，然后执行 "
                "bash scripts/install_gjp_auto_sync.sh run-once"
            )
            if session_expired:
                title = "管家婆会话失效，复制同步停了"
            write_sync_alert(
                {
                    "ok": False,
                    "level": "error",
                    "title": title,
                    "code": -11 if session_expired else None,
                    "message": last_reason or last_result.get("summary") or "sync_failed",
                    "action": action,
                    "session_expired": session_expired,
                    "attempts": MAX_ATTEMPTS,
                    "summary": last_result.get("summary"),
                },
                cfg,
            )
            _log(
                f"[ALERT] ★★★ {title} · {last_reason[:200]} · "
                f"attempts={MAX_ATTEMPTS} · 见 {_hub_alert_hint(cfg)} ★★★\n"
            )
            return 1

        _log(f"[OK] incremental_sync done attempts={attempt} summary={last_result.get('summary')}\n")
        return 0
    except TimeoutError:
        cfg = {}
        try:
            cfg = load_config()
        except Exception:  # noqa: BLE001
            pass
        write_sync_alert(
            {
                "ok": False,
                "level": "error",
                "title": "管家婆复制同步超时",
                "message": "gjp_auto_sync 超过超时上限被终止",
                "action": "检查本机网络 / Aper 代理后补跑：GJP_SYNC_FORCE=1 bash scripts/run_gjp_auto_sync_1730.sh",
                "session_expired": False,
            },
            cfg or None,
        )
        _log("[TIMEOUT] ★★★ gjp_auto_sync 超过超时上限，已终止 ★★★\n")
        return 1
    finally:
        signal.alarm(0)  # 取消闹钟
        _release_lock()


def _hub_alert_hint(cfg: dict) -> str:
    hub = Path(cfg.get("data_hub") or DEFAULT_HUB)
    return str(hub / "_系统" / "sync_alert.json")


if __name__ == "__main__":
    raise SystemExit(main())
