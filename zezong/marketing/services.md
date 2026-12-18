# ZZMarketing Services

> 创建日期：2026-12-17  \n> 版本：v0.1  \n> 状态：开发中

## 一、服务层架构

```
services/
├── __init__.py
├── aitoearn.py    # AiToEarn 集成服务
├── postiz.py      # Postiz 集成服务
└── marketing.py   # 统一营销服务
```

## 二、服务接口

### 2.1 AiToEarn 服务

```python
class AiToEarnService:
    async def generate_content(self, product_id: str, platform: str, content_type: str) -> dict:
        """生成营销内容"""
        pass
    
    async def publish_post(self, content_id: str, platforms: list) -> dict:
        """发布内容"""
        pass
    
    async def receive_inquiry(self, platform: str, user_id: str, message: str) -> dict:
        """接收询盘"""
        pass
```

### 2.2 Postiz 服务

```python
class PostizService:
    async def connect_platform(self, platform: str, credentials: dict) -> bool:
        """连接平台账号"""
        pass
    
    async def generate_content(self, product_id: str, platform: str, language: str) -> dict:
        """生成营销内容"""
        pass
    
    async def publish_post(self, content_id: str, platforms: list) -> dict:
        """发布内容"""
        pass
```

### 2.3 统一营销服务

```python
class MarketingService:
    async def generate营销内容(self, product_id: str, platforms: list) -> dict:
        """生成跨平台营销内容"""
        pass
    
    async def publish营销内容(self, content_id: str, platforms: list) -> dict:
        """发布营销内容"""
        pass
    
    async def 计算收益(self, product_id: str, start_date: str, end_date: str) -> dict:
        """计算营销收益"""
        pass
```

## 三、实现计划

- [ ] AiToEarn 服务实现
- [ ] Postiz 服务实现
- [ ] 统一营销服务实现
- [ ] 平台账号管理
- [ ] 内容生成集成
- [ ] 发布任务集成
