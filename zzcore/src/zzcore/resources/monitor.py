"""ZZCore resource monitor - 系统资源监控。"""

from __future__ import annotations

import psutil


class ResourceMonitor:
    """系统资源监控器。"""
    
    def __init__(self):
        """初始化资源监控器。"""
        self._memory = psutil.virtual_memory()
        self._cpu = psutil.cpu_percent(interval=0.1)
        self._disk = psutil.disk_usage("/")
    
    def get_memory(self) -> dict:
        """获取内存状态。"""
        mem = psutil.virtual_memory()
        return {
            "total": mem.total,
            "available": mem.available,
            "used": mem.used,
            "percent": mem.percent,
        }
    
    def get_cpu(self) -> dict:
        """获取CPU状态。"""
        cpu = psutil.cpu_percent(interval=0.1)
        return {
            "percent": cpu,
        }
    
    def get_disk(self) -> dict:
        """获取磁盘状态。"""
        disk = psutil.disk_usage("/")
        return {
            "total": disk.total,
            "used": disk.used,
            "free": disk.free,
            "percent": disk.percent,
        }
    
    def get_all(self) -> dict:
        """获取所有资源状态。"""
        return {
            "memory": self.get_memory(),
            "cpu": self.get_cpu(),
            "disk": self.get_disk(),
        }
    
    def check_omlx(self) -> dict:
        """检查oMLX服务状态。"""
        import subprocess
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
    
    def check_zzgate(self) -> dict:
        """检查ZZGate服务状态。"""
        import subprocess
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
