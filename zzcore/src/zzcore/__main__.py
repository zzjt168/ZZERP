"""ZZCore CLI - 任务调度、资源监控、模型调用。

用法：
  python -m zzcore cli health           # 系统健康检查
  python -m zzcore cli task submit      # 提交任务
  python -m zzcore cli task list        # 列出任务
  python -m zzcore cli resource status  # 资源状态
  python -m zzcore cli model registry   # 模型注册表
"""

from __future__ import annotations

import argparse
import sys

from zzcore.cli import main

raise SystemExit(main())
