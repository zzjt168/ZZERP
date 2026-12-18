# ZZMarketing 模块设计

> 创建日期：2026-12-17  
> 版本：v0.1  
> 状态：设计中

## 一、模块定位

**ZZMarketing** 是 ZZERP 的统一营销网关模块，负责整合 AiToEarn 和 Postiz 的能力，为 AI 总管提供一致的营销接口。

**核心职责：**
- 统一调度多个营销服务（AiToEarn、Postiz）
- 管理各平台账号授权
- 提供商品资料获取接口
- 生成 AI 营销内容
- 管理发布流程与结果反馈
- 关联询盘与订单
- 计算营销成本与收益

**架构原则：**
- 不重复造轮子：复用成熟开源项目
- 统一接口：AI 总管只需调用 ZZMarketing API
- 数据安全：不收集用户平台 Token
- 本地优先：Mac Studio M3 Ultra 执行本地任务

## 二、架构设计

```
                ZZMarketing (ZZERP 内置模块)
                          │
          ┌───────────────┴───────────────┐
          │                               │
  AiToEarn 接口                    Postiz 接口
  (本地/MCP)                   (Docker 部署)
          │                               │
          └───────────────┬───────────────┘
                          │
              ZZERP AI 总管
               (统一调用)
```

## 三、核心能力

### 3.1 平台账号管理

| 功能 | AiToEarn | Postiz | 实现方式 |
|------|----------|--------|----------|
| 抖音 | ✅ | ❌ | AiToEarn 官方 Relay |
| 小红书 | ✅ | ❌ | AiToEarn 官方 Relay |
| 快手 | ✅ | ❌ | AiToEarn 官方 Relay |
| B站 | ✅ | ❌ | AiToEarn 官方 Relay |
| 视频号 | ✅ | ❌ | AiToEarn 官方 Relay |
| 公众号 | ✅ | ❌ | AiToEarn 官方 Relay |
| TikTok | ❌ | ✅ | Postiz 官方 OAuth |
| YouTube | ❌ | ✅ | Postiz 官方 OAuth |
| Facebook | ❌ | ✅ | Postiz 官方 OAuth |
| Instagram | ❌ | ✅ | Postiz 官方 OAuth |
| LinkedIn | ❌ | ✅ | Postiz 官方 OAuth |

### 3.2 内容生成

| 功能 | AiToEarn | Postiz | ZZMarketing 实现 |
|------|----------|--------|------------------|
| 文案生成 | ✅ | ✅ | 调用本地模型生成中文，AiToEarn 生成英文 |
| 图片生成 | ✅ | ✅ | 调用 Nano Banana Pro 或本地模型 |
| 视频生成 | ✅ | ✅ | 调用 MiniMax H3 或 VideoSpider |
| 批量生成 | ✅ | ✅ | 并行任务分发 |

### 3.3 发布与调度

| 功能 | 实现方式 |
|------|----------|
| 定时发布 | ZZMarketing 统一调度队列 |
| 草稿管理 | 本地数据库存储 |
| 发布日历 | Vue 组件展示 |
| 发布结果 | 实时反馈至 ERP |

### 3.4 数据与收益

| 功能 | 实现方式 |
|------|----------|
| 询盘回收 | ZZMarketing 统一接口 |
| 客户归因 | 时间戳匹配 |
| 订单关联 | ERP 订单 ID |
| 成本核算 | 记录每条发布成本 |
| 收益统计 | ZZProfit 接口 |

## 四、接口设计

### 4.1 统一接口规范

**请求头：**
```json
{
  "Authorization": "Bearer <ZZERP-JWT>",
  "X-ZZMarketing-Version": "1.0"
}
```

**响应格式：**
```json
{
  "code": 200,
  "message": "success",
  "data": {
    // 具体数据
  }
}
```

### 4.2 核心 API

#### 4.2.1 商品资料获取

```
GET /api/marketing/products/:id
```

**参数：**
- `id`：商品 ID（ERP 内部 ID）

**返回：**
- 商品名称、规格、库存、成本、售价
- 产品图片、视频
- 详细描述（中英文）

#### 4.2.2 内容生成

```
POST /api/marketing/content/generate
```

**请求：**
```json
{
  "product_id": 123,
  "platform": "douyin",
  "content_type": "video",
  "prompt": "短视频，突出产品优势",
  "language": "zh-CN",
  "api_key": null  // null 表示使用本地模型
}
```

**返回：**
```json
{
  "content_id": "cnt_abc123",
  "text": "产品文案...",
  "images": ["img_1.jpg", "img_2.jpg"],
  "videos": ["vid_1.mp4"]
}
```

#### 4.2.3 发布任务创建

```
POST /api/marketing/posts/create
```

**请求：**
```json
{
  "content_id": "cnt_abc123",
  "platforms": ["douyin", "xiaohongshu"],
  "schedule_time": "2026-12-18T10:00:00+08:00",
  "brand_channels": ["官方账号", "分销号1"]
}
```

**返回：**
```json
{
  "post_id": "pst_xyz789",
  "scheduled_time": "2026-12-18T10:00:00+08:00",
  "status": "scheduled"
}
```

#### 4.2.4 询盘反馈

```
POST /api/marketing/inquiries/receive
```

**请求：**
```json
{
  "platform": "douyin",
  "user_id": "user_abc",
  "user_name": "张三",
  "message": "这个产品多少钱？",
  "post_id": "pst_xyz789",
  "timestamp": "2026-12-17T15:30:00+08:00"
}
```

**返回：**
```json
{
  "inquiry_id": "inq_def456",
  "customer_id": "cust_789",
  "converted": false
}
```

#### 4.2.5 成本与收益

```
GET /api/marketing/metrics
```

**返回：**
```json
{
  "total_posts": 100,
  "total_inquiries": 25,
  "total_conversions": 5,
  "total_cost": 1000.00,
  "total_revenue": 5000.00,
  "ai_contribution": 3000.00
}
```

## 五、部署方案

### 5.1 开发环境（本地）

```bash
# 克隆 AiToEarn 仓库
git clone https://github.com/yikart/AiToEarn.git ~/ai-earn
cd ~/ai-earn
npm install
cp .env.example .env
# 配置本地数据库和 JWT_SECRET
node scripts/dev.js
```

### 5.2 生产环境（Docker）

```bash
# Postiz 部署
git clone https://github.com/gitroomhq/postiz-app.git ~/postiz
cd ~/postiz
docker-compose up -d
```

### 5.3 ZZMarketing 集成

```bash
# 在 ZZERP 根目录创建 ZZMarketing 模块
mkdir -p zezong/marketing
cp -r ~/ai-earn/skills/aitoearn zezong/marketing/
# 创建 ZZMarketing API 网关
# 集成 ERP 数据库
```

## 六、实施计划

### P0-1：代码研究（已完成）
- [x] AiToEarn 代码研究
- [x] Postiz 代码研究
- [x] 开源许可证审查

### P0-2：隔离环境部署（进行中）
- [ ] AiToEarn 本地部署
- [ ] Postiz Docker 部署
- [ ] API 接口验证

### P0-3：ZZMarketing 模块开发
- [ ] 统一接口设计
- [ ] 平台账号管理
- [ ] 商品资料接口
- [ ] 内容生成接口
- [ ] 发布任务接口
- [ ] 询盘反馈接口
- [ ] 成本收益接口

### P1：真实商业试验
- [ ] 以汽车端子为试验商品
- [ ] 实现一句话生成营销内容
- [ ] 实现真实询盘与订单关联
- [ ] 实现收益归因

### P2：全面推广
- [ ] 拓展国内外营销平台
- [ ] 增加更多商品支持
- [ ] 优化 AI 营销策略

## 七、风险与挑战

### 7.1 平台授权
- 抖音、小红书等平台需要 OAuth 授权
- 部分平台需要审核开发者账号
- **解决方案**：使用 AiToEarn 官方 Relay

### 7.2 数据安全
- 不存储用户平台 Token
- 使用 JWT 加密通信
- **解决方案**：ZZMarketing 只传递 Token，不存储

### 7.3 成本控制
- 云端模型调用产生费用
- 需要精确统计成本
- **解决方案**：本地优先，云端预算可控

### 7.4 合规风险
- 禁止刷量、垃圾信息
- 遵守各平台规则
- **解决方案**：只使用官方 API，不自动化操作

## 八、下一步行动

1. **立即执行：**
   - AiToEarn 本地部署验证
   - Postiz Docker 部署验证
   - ZZMarketing 模块开发

2. **短期目标（1周内）：**
   - 完成 ZZMarketing MVP
   - 实现汽车端子真实营销闭环
   - 提供收益统计报表

3. **长期目标（1个月内）：**
   - 支持所有国内外主流平台
   - 实现智能询盘分配
   - 实现 AI 自我造血率统计

## 九、参考文档

- [AiToEarn 官方文档](https://docs.aitoearn.ai/zh/home)
- [Postiz 官方文档](https://docs.postiz.com)
- [ZZERP 开发规范](AGENTS.md)
- [项目开发计划](PROJECT_PLAN.md)
