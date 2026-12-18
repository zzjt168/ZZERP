"""ZZCore - 泽众智管 AI 交易内核。

高性能任务调度、资源管理、并发处理。
"""

__version__ = "0.1.0"
__author__ = "ZZERP Team"
__email__ = "zzjt168@gmail.com"

# 导入核心模块
from .resources.monitor import ResourceMonitor

__all__ = ["ResourceMonitor", "__version__"]
