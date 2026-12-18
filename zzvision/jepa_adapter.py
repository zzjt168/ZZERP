"""
360-JEPA 接口适配器

用途：为 ZZVision 提供统一的视觉感知接口，隐藏 JEPA 技术细节。

作者: OpenClaw Agent
创建日期: 2026-12-19
版本: v1.0
许可证: MIT (引用自 360-JEPA 项目)
"""

import os
import json
from typing import Dict, Any, Optional, Union
from pathlib import Path
import yaml

# 360-JEPA 备份目录路径
JEPA_BACKUP_DIR = Path(__file__).parent.parent / "360-JEPA-backup"

# 配置文件路径
JEPA_CONFIG_PATH = Path(__file__).parent / "config" / "jepa.yaml"


class JEPAAdapter:
    """360-JEPA 适配器类"""
    
    def __init__(self, config_path: Optional[Union[str, Path]] = None):
        """
        初始化适配器
        
        Args:
            config_path: 配置文件路径，默认使用 zzvision/config/jepa.yaml
        """
        self.config_path = config_path or JEPA_CONFIG_PATH
        self.config = self._load_config()
        self.model_dir = JEPA_BACKUP_DIR
        
    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件（支持 YAML 和 JSON）"""
        if isinstance(self.config_path, str):
            self.config_path = Path(self.config_path)
            
        if self.config_path.exists():
            with open(self.config_path, 'r', encoding='utf-8') as f:
                content = f.read()
                # 根据文件扩展名决定解析方式
                if self.config_path.suffix in ['.yaml', '.yml']:
                    return yaml.safe_load(content) or {}
                else:
                    return json.loads(content)
        return {
            "model_type": "vjepa",
            "resolution": 224,
            "use_cuda": True
        }
    
    def analyze_image(self, image_path: str) -> Dict[str, Any]:
        """
        分析图像
        
        Args:
            image_path: 图像文件路径
            
        Returns:
            分析结果字典
        """
        # TODO: 实现 JEPA 图像分析
        return {
            "status": "pending",
            "message": "JEPA 模型加载中",
            "results": []
        }
    
    def analyze_video(self, video_path: str) -> Dict[str, Any]:
        """
        分析视频
        
        Args:
            video_path: 视频文件路径
            
        Returns:
            分析结果字典
        """
        # TODO: 实现 JEPA 视频分析
        return {
            "status": "pending",
            "message": "JEPA 模型加载中",
            "results": []
        }
    
    def get_model_info(self) -> Dict[str, Any]:
        """获取模型信息"""
        return {
            "name": "360-JEPA",
            "type": "visual perception",
            "license": "MIT",
            "version": "1.0.0",
            "backup_dir": str(self.model_dir),
            "config_path": str(self.config_path)
        }


# 全局实例
_jepa_adapter: Optional[JEPAAdapter] = None


def get_jepa_adapter() -> JEPAAdapter:
    """获取全局 JEPA 适配器实例"""
    global _jepa_adapter
    if _jepa_adapter is None:
        _jepa_adapter = JEPAAdapter()
    return _jepa_adapter


def reset_jepa_adapter():
    """重置全局 JEPA 适配器实例"""
    global _jepa_adapter
    _jepa_adapter = None
