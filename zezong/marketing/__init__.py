"""
ZZMarketing 统一营销网关
====================

统一调度 AiToEarn 和 Postiz，为 AI 总管提供一致接口

主要功能:
- 统一营销入口
- 多平台内容发布
- 营销数据分析
- 真实询盘管理
"""

__version__ = "0.1.0"
__author__ = "泽众智管团队"

from .api import app

__all__ = ["app"]
