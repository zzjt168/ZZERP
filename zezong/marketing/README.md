# ZZMarketing 统一营销网关

## 模块概述

ZZMarketing 是泽众 ERP 的统一营销网关，负责调度 AiToEarn 和 Postiz，为 AI 总管提供一致的营销接口。

## 功能特性

### 1. 统一入口

- 为 AI 总管提供统一的营销接口
- 隐藏底层平台差异
- 支持多平台内容发布

### 2. 多平台支持

#### 国内平台 (AiToEarn)

- 抖音
- 小红书
- 快手
- B站
- 视频号
- 公众号

#### 海外平台 (Postiz)

- TikTok
- YouTube
- Facebook
- Instagram
- LinkedIn
- Threads
- X (Twitter)
- Pinterest

### 3. 营销数据分析

- 营销活动统计
- 内容发布统计
- 询盘转化分析
- AI 投资回报率统计

### 4. 真实询盘管理

- 自动捕获询盘
- 智能询盘分配
- 订单归因统计

## 目录结构

```
zezong/marketing/
├── api/              # API 网关
│   ├── __init__.py
│   └── routes.py     # API 路由
├── services/         # 服务层
│   ├── __init__.py
│   ├── aitoearn.py   # AiToEarn 服务
│   ├── postiz.py     # Postiz 服务
│   └── marketing.py  # 统一营销服务
├── models/           # 数据模型
│   ├── __init__.py
│   ├── content.py    # 内容模型
│   ├── post.py       # 发布模型
│   └── inquiry.py    # 询盘模型
├── utils/            # 工具函数
│   ├── __init__.py
│   ├── auth.py       # 认证工具
│   └── metrics.py    # 指标工具
├── __init__.py       # 模块初始化
└── README.md         # 本文件
```

## API 文档

### 营销活动

- `POST /api/marketing/campaigns` - 创建营销活动
- `GET /api/marketing/campaigns` - 获取营销活动列表
- `GET /api/marketing/campaigns/{id}` - 获取营销活动详情
- `PUT /api/marketing/campaigns/{id}` - 更新营销活动
- `DELETE /api/marketing/campaigns/{id}` - 删除营销活动

### 内容发布

- `POST /api/marketing/posts` - 创建内容发布
- `GET /api/marketing/posts` - 获取内容发布列表
- `POST /api/marketing/posts/{id}/publish` - 发布内容

### 询盘管理

- `GET /api/marketing/inquiries` - 获取询盘列表
- `POST /api/marketing/inquiries` - 创建询盘
- `PUT /api/marketing/inquiries/{id}` - 更新询盘状态

### 数据分析

- `GET /api/marketing/metrics` - 获取营销指标
- `GET /api/marketing/roi` - 获取投资回报率
- `GET /api/marketing/analytics` - 获取营销分析报告

## 快速开始

### 1. 安装依赖

```bash
cd zezong/marketing
pip install -r requirements.txt
```

### 2. 配置环境变量

```bash
# AiToEarn 配置
export AITOEARN_API_URL="https://aitoearn.cn/api/unified/mcp"
export AITOEARN_API_KEY="your_api_key_here"

# Postiz 配置
export POSTIZ_API_URL="https://api.postiz.com"
export POSTIZ_API_KEY="your_api_key_here"
```

### 3. 启动服务

```bash
uvicorn app:app --reload
```

### 4. 访问 API 文档

打开浏览器访问 `http://localhost:8000/docs`

## 与 ZZERP 集成

### 1. 添加路由

在 `web/src/router/index.js` 中添加：

```javascript
Object.assign(realViews, {
  // ... 其他路由
  ZZMarketing: () => import('@/views/ZZMarketing/ZZMarketing.vue'),
});
```

### 2. 添加菜单

在 `web/src/config/menu.js` 中添加：

```javascript
{ 
  id: 'ai_customer_marketing', 
  title: 'ZZMarketing营销网关', 
  legacy: '', 
  view: true, 
  path: '/ai/customer/marketing', 
  name: 'ZZMarketing',
  perms: ['erp.marketing.read', 'erp.marketing.write']
}
```

## 运维指南

### 1. 日志查看

```bash
tail -f logs/marketing.log
```

### 2. 健康检查

```bash
curl http://localhost:8000/health
```

### 3. 性能监控

```bash
# 查看 API 响应时间
curl -w "@curl-format.txt" -o /dev/null -s http://localhost:8000/api/marketing/metrics
```

## 常见问题

### 1. 如何连接 AiToEarn？

参考 `docs/AITOEARN_RESEARCH.md`

### 2. 如何连接 Postiz？

参考 `docs/POSTIZ_RESEARCH.md`

### 3. 如何统计 AI 投资回报率？

参见 `docs/ZZMARKETING_DESIGN.md` 中的指标定义

## 联系人

- 技术负责人：[您的名字]
- 邮箱：[您的邮箱]
- 创建日期：2026-12-17
