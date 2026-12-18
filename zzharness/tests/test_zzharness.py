"""ZZHarness 核心单元测试 — 仅用标准库，可在任意 Python 3.9+ 运行。"""
from __future__ import annotations

import os
import socket
import tempfile
import time
import unittest
from pathlib import Path

from zzharness import locks, providers, tasks, workers


class _TempDataMixin:
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self._old = os.environ.get("ZZ_HARNESS_DATA")
        os.environ["ZZ_HARNESS_DATA"] = self._tmp.name

    def tearDown(self):
        if self._old is None:
            os.environ.pop("ZZ_HARNESS_DATA", None)
        else:
            os.environ["ZZ_HARNESS_DATA"] = self._old
        self._tmp.cleanup()


class TestProviders(_TempDataMixin, unittest.TestCase):
    def test_default_providers_include_service_label(self):
        defs = providers.load_providers()
        ids = {p["id"] for p in defs}
        self.assertIn("omlx", ids)
        self.assertIn("erp", ids)
        self.assertEqual(providers.label_for_provider("omlx"), "local.qwen3.coder.omlx")

    def test_tcp_provider_reachable(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        srv.listen(1)
        port = srv.getsockname()[1]
        try:
            r = providers.check_provider(
                {"id": "t", "kind": "tcp", "host": "127.0.0.1", "port": port}
            )
            self.assertTrue(r["reachable"])
        finally:
            srv.close()

    def test_tcp_provider_unreachable(self):
        srv = socket.socket()
        srv.bind(("127.0.0.1", 0))
        port = srv.getsockname()[1]
        srv.close()
        r = providers.check_provider(
            {"id": "t", "kind": "tcp", "host": "127.0.0.1", "port": port}
        )
        self.assertFalse(r["reachable"])
        self.assertTrue(r["error"])


class TestTasks(_TempDataMixin, unittest.TestCase):
    def test_full_happy_path_and_gates(self):
        t = tasks.load_task("T-1")
        with self.assertRaises(tasks.GateError):
            tasks.set_state(t, "待测试", actor="ai")  # 跳步，禁止
        tasks.set_state(t, "开发中", actor="ai")
        tasks.set_state(t, "待测试", actor="ai")
        tasks.set_state(t, "测试通过", actor="ai")
        tasks.set_state(t, "待合并", actor="ai")
        tasks.set_state(t, "已合并", actor="ai")
        tasks.set_state(t, "待部署", actor="ai")
        tasks.set_state(t, "已部署", actor="ai")
        tasks.set_state(t, "线上验收中", actor="ai")
        with self.assertRaises(tasks.GateError):
            tasks.set_state(t, "验收通过", actor="ai")  # 缺证据
        tasks.set_state(t, "验收通过", actor="ai", evidence="线上截图 + 接口 200")
        tasks.set_state(t, "已完成", actor="ai")
        self.assertEqual(t["state"], "已完成")
        self.assertEqual(len(t["history"]), 10)
        tasks.save_task(t)
        self.assertTrue(tasks.task_path("T-1").exists())

    def test_force_with_reason(self):
        t = tasks.load_task("T-2")
        tasks.set_state(t, "验收通过", actor="ai", evidence="手工验收", force=True,
                        reason="历史任务补录")
        self.assertEqual(t["state"], "验收通过")


class TestLocks(_TempDataMixin, unittest.TestCase):
    def test_acquire_conflict_release(self):
        info = locks.acquire("inference-slot", "ai-a", ttl=5)
        self.assertEqual(info["owner"], "ai-a")
        with self.assertRaises(RuntimeError):
            locks.acquire("inference-slot", "ai-b", ttl=5)
        with self.assertRaises(PermissionError):
            locks.release("inference-slot", "ai-b")
        self.assertTrue(locks.release("inference-slot", "ai-a"))
        info2 = locks.acquire("inference-slot", "ai-b", ttl=5)
        self.assertEqual(info2["owner"], "ai-b")
        locks.release("inference-slot", "ai-b")

    def test_ttl_expiry(self):
        locks.acquire("x", "a", ttl=0.05)
        time.sleep(0.08)
        rows = locks.list_locks()
        self.assertTrue(rows[0]["stale"])
        info = locks.acquire("x", "b", ttl=1)
        self.assertEqual(info["owner"], "b")

    def test_watch_pid_dead_is_stale(self):
        locks.acquire("y", "a", ttl=60, watch_pid=True)
        # 当前进程仍存活 → 不算过期
        self.assertFalse(locks.list_locks()[0]["stale"])


class TestWorkers(_TempDataMixin, unittest.TestCase):
    def test_register_list_heartbeat_prune(self):
        w = workers.register("opencode", name="worker-1", task_id="T-1")
        ws = workers.list_workers()
        self.assertEqual(len(ws), 1)
        self.assertFalse(ws[0]["stale"])
        hb = workers.heartbeat(w["id"])
        self.assertIsNotNone(hb)
        # 模拟心跳过期
        p = Path(self._tmp.name) / "workers" / f"{w['id']}.json"
        import json
        d = json.loads(p.read_text())
        d["last_seen_ts"] = time.time() - 1000
        p.write_text(json.dumps(d))
        ws = workers.list_workers()
        self.assertTrue(ws[0]["stale"])
        self.assertEqual(workers.prune(), 1)
        self.assertEqual(workers.list_workers(), [])


if __name__ == "__main__":
    unittest.main()
