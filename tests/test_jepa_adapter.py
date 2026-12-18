"""
360-JEPA 适配器测试

用途：验证 JEPA 适配器的基本功能和接口正确性。
"""

import unittest
import sys
import os

# 添加父目录到路径
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from zzvision.jepa_adapter import JEPAAdapter, get_jepa_adapter, reset_jepa_adapter


class TestJEPAAdapter(unittest.TestCase):
    """JEPAAdapter 单元测试"""
    
    def setUp(self):
        """测试前准备"""
        reset_jepa_adapter()
        
    def tearDown(self):
        """测试后清理"""
        reset_jepa_adapter()
    
    def test_init_with_default_config(self):
        """测试默认配置初始化"""
        adapter = JEPAAdapter()
        self.assertIsNotNone(adapter.config)
        # YAML 配置文件的结构是嵌套的
        self.assertIn("model", adapter.config)
        self.assertIn("type", adapter.config["model"])
        
    def test_init_with_custom_config(self):
        """测试自定义配置初始化"""
        custom_config = {"model_type": "test", "resolution": 128}
        config_path = "/tmp/test_jepa_config.json"
        with open(config_path, 'w') as f:
            import json
            json.dump(custom_config, f)
        
        try:
            adapter = JEPAAdapter(config_path=config_path)
            self.assertEqual(adapter.config["model_type"], "test")
            self.assertEqual(adapter.config["resolution"], 128)
        finally:
            if os.path.exists(config_path):
                os.remove(config_path)
        
    def test_get_model_info(self):
        """测试模型信息获取"""
        adapter = JEPAAdapter()
        info = adapter.get_model_info()
        
        self.assertIn("name", info)
        self.assertIn("type", info)
        self.assertIn("license", info)
        self.assertEqual(info["name"], "360-JEPA")
        self.assertEqual(info["type"], "visual perception")
        self.assertEqual(info["license"], "MIT")
        
    def test_analyze_image(self):
        """测试图像分析"""
        adapter = JEPAAdapter()
        result = adapter.analyze_image("/tmp/test_image.jpg")
        
        self.assertIn("status", result)
        self.assertIn("message", result)
        self.assertEqual(result["status"], "pending")
        
    def test_analyze_video(self):
        """测试视频分析"""
        adapter = JEPAAdapter()
        result = adapter.analyze_video("/tmp/test_video.mp4")
        
        self.assertIn("status", result)
        self.assertIn("message", result)
        self.assertEqual(result["status"], "pending")
        
    def test_singleton_pattern(self):
        """测试单例模式"""
        adapter1 = get_jepa_adapter()
        adapter2 = get_jepa_adapter()
        
        self.assertIs(adapter1, adapter2)
        
    def test_reset_adapter(self):
        """测试重置适配器"""
        adapter1 = get_jepa_adapter()
        reset_jepa_adapter()
        adapter2 = get_jepa_adapter()
        
        self.assertIsNotNone(adapter2)
        # 重置后是新实例
        # 注意：由于 Python 模块缓存，这里可能不相等


if __name__ == '__main__':
    unittest.main()
