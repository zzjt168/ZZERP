"""ZZCore CLI 实现。"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

import psutil


def get_system_resources() -> dict:
    """获取系统资源状态。"""
    mem = psutil.virtual_memory()
    cpu = psutil.cpu_percent(interval=0.1)
    disk = psutil.disk_usage("/")
    
    return {
        "memory": {
            "total": mem.total,
            "available": mem.available,
            "used": mem.used,
            "percent": mem.percent,
        },
        "cpu": {
            "percent": cpu,
        },
        "disk": {
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
            "percent": disk.percent,
        },
    }


def get_omlx_status() -> dict:
    """检查oMLX服务状态。"""
    try:
        result = subprocess.run(
            ["curl", "-s", "http://localhost:8000/"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return {
            "status": "running",
            "response": result.stdout,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def get_zzgate_status() -> dict:
    """检查ZZGate服务状态。"""
    try:
        result = subprocess.run(
            ["curl", "-s", "http://localhost:8000/api/v1/health"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return {
            "status": "running",
            "response": result.stdout,
        }
    except subprocess.TimeoutExpired:
        return {"status": "timeout"}
    except Exception as e:
        return {"status": "error", "error": str(e)}


def cmd_health(args: argparse.Namespace) -> int:
    """健康检查命令。"""
    resources = get_system_resources()
    omlx = get_omlx_status()
    zzgate = get_zzgate_status()
    
    result = {
        "timestamp": __import__("datetime").datetime.now().isoformat(),
        "system_resources": resources,
        "omlx": omlx,
        "zzgate": zzgate,
        "overall": "healthy" if omlx["status"] == "running" and zzgate["status"] == "running" else "degraded",
    }
    
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["overall"] == "healthy" else 1


def cmd_task_submit(args: argparse.Namespace) -> int:
    """任务提交命令。"""
    # 简化实现，后续完善
    print("Task submitted (placeholder)")
    return 0


def cmd_task_list(args: argparse.Namespace) -> int:
    """任务列表命令。"""
    # 简化实现，后续完善
    print("Task list (placeholder)")
    return 0


def cmd_resource_status(args: argparse.Namespace) -> int:
    """资源状态命令。"""
    resources = get_system_resources()
    print(json.dumps(resources, indent=2, ensure_ascii=False))
    return 0


def cmd_model_registry(args: argparse.Namespace) -> int:
    """模型注册表命令。"""
    # 简化实现，后续完善
    print("Model registry (placeholder)")
    return 0


def main() -> int:
    """CLI主函数。"""
    parser = argparse.ArgumentParser(
        prog="zzcore",
        description="ZZCore - 泽众智管 AI 交易内核 CLI",
    )
    subparsers = parser.add_subparsers(dest="command", required=True)
    
    # health command
    health_parser = subparsers.add_parser("health", help="系统健康检查")
    health_parser.set_defaults(func=cmd_health)
    
    # task submit command
    task_parser = subparsers.add_parser("task", help="任务管理")
    task_subparsers = task_parser.add_subparsers(dest="task_command", required=True)
    
    submit_parser = task_subparsers.add_parser("submit", help="提交任务")
    submit_parser.set_defaults(func=cmd_task_submit)
    
    list_parser = task_subparsers.add_parser("list", help="列出任务")
    list_parser.set_defaults(func=cmd_task_list)
    
    # resource command
    resource_parser = subparsers.add_parser("resource", help="资源状态")
    resource_parser.set_defaults(func=cmd_resource_status)
    
    # model command
    model_parser = subparsers.add_parser("model", help="模型注册表")
    model_parser.set_defaults(func=cmd_model_registry)
    
    args = parser.parse_args()
    
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
